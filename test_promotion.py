"""Regression tests. All writes stay in fresh temporary directories."""
from dataclasses import replace
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

from demo import FIXTURE, MISSING, PRIOR, NEXT, apply
from promotion import render

SOURCE = FIXTURE.read_bytes()
SIMPLE = b'image:\n  repository: old\n  digest: ""\n  tag: old\ndatabase:\n  name: demo\n'


class PromotionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "values.yaml"

    def refused(self, content):
        self.path.write_bytes(content)
        with self.assertRaises(ValueError):
            apply(self.path, NEXT)
        self.assertEqual(self.path.read_bytes(), content)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_single_image_updates_all_three_fields(self):
        doc = yaml.safe_load(render(SIMPLE, NEXT))
        self.assertEqual(doc["image"], vars(NEXT))
        self.assertEqual(doc["database"], {"name": "demo"})

    def test_wrong_section(self):
        self.refused(MISSING)

    def test_nested_image_is_not_the_root_target(self):
        self.refused(b"another:\n" + b"".join(b"  " + s for s in SIMPLE.splitlines(True)))

    def test_duplicate_image(self):
        self.refused(SIMPLE + b"image: {}\n")

    def test_quoted_duplicate_digest(self):
        self.refused(SIMPLE.replace(b"  tag:", b'  "digest": copy\n  tag:'))

    def test_missing_field_cannot_borrow_from_example(self):
        self.refused(SOURCE.replace(b"  digest:", b"  previous:", 1))

    def test_invalid_shapes(self):
        for bad in (b"[]", b"image: null", b"image: [", b"image: {}", b"",
                    SIMPLE + b"---\nimage: {}\n", SIMPLE.replace(b"tag: old", b"tag: [old]"),
                    SIMPLE.replace(b"tag: old", b"tag: |\n    old"), SIMPLE + b"\xff"):
            with self.subTest(case=bad):
                self.refused(bad)

    def test_aliases_and_explicit_tags(self):
        self.refused(SIMPLE.replace(b"image:", b"image: &base") + b"alias: *base\n")
        self.refused(SIMPLE.replace(b"tag: old", b"tag: !!str old"))

    def test_invalid_release(self):
        for key, value in (("repository", "other.invalid/app"), ("digest", "latest"),
                           ("digest", "sha256:" + "b" * 63), ("tag", "main")):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                replace(NEXT, **{key: value})

    def test_other_section_has_identical_keys(self):
        desired = SOURCE.replace(PRIOR.digest.encode(), NEXT.digest.encode(), 1)
        desired = desired.replace(PRIOR.tag.encode(), NEXT.tag.encode(), 1)
        self.assertEqual(render(SOURCE, NEXT), desired)

    def test_comments_crlf_and_unicode_survive(self):
        before = "# revisão\n".encode() + SOURCE
        before = before.replace(b"\n  pullPolicy:", b"  # keep\n  pullPolicy:").replace(b"\n", b"\r\n")
        after = render(before, NEXT)
        self.assertIn(b"  # keep\r\n", after)
        self.assertEqual(render(after, PRIOR), before)

    def test_repeated_application_skips_replace(self):
        self.path.write_bytes(SOURCE)
        self.assertTrue(apply(self.path, NEXT))
        promoted = self.path.read_bytes()
        with patch.object(Path, "replace") as swap:
            self.assertFalse(apply(self.path, NEXT))
            swap.assert_not_called()
        self.assertEqual(self.path.read_bytes(), promoted)

    def test_revert_exact_fixture(self):
        self.path.write_bytes(SOURCE)
        self.assertTrue(apply(self.path, NEXT))
        self.assertTrue(apply(self.path, PRIOR))
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_cli_rejects_bad_target(self):
        result = subprocess.run([sys.executable, "-B", str(FIXTURE.with_name("demo.py")),
                                 "--rehearse", "--missing"], cwd=self.path.parent,
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"missing top-level image section", result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(list(self.path.parent.iterdir()), [])
