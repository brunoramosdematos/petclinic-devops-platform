"""Inspect a proposed edit or rehearse it against a disposable lab copy."""
import argparse
from difflib import unified_diff
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from promotion import Image, render

FIXTURE = Path(__file__).with_name("values.yaml")
REPO = "registry.example.invalid/workshop/petclinic"
PRIOR = Image(REPO, "sha256:" + "a" * 64, "c" * 40)
NEXT = Image(REPO, "sha256:" + "b" * 64, "d" * 40)
MISSING = b'example:\n  repository: old\n  digest: ""\n  tag: old\ndatabase:\n  name: demo\n'


def apply(path, release):
    before = path.read_bytes()
    after = render(before, release)
    if before == after:
        return False
    # Used only within the exercise's new temporary directory.
    pending = path.with_suffix(".pending")
    with pending.open("xb") as stream:
        stream.write(after)
    pending.replace(path)
    return True


def rehearse(source):
    with TemporaryDirectory() as folder:
        path = Path(folder) / "values.yaml"
        path.write_bytes(source)
        if not apply(path, NEXT):
            raise RuntimeError("expected a change")
        print("PASS | promoted the temporary copy")
        if apply(path, NEXT):
            raise RuntimeError("repeat rewrote the copy")
        print("PASS | repeat skipped the write")
        if not apply(path, PRIOR) or path.read_bytes() != source:
            raise RuntimeError("original bytes differ after revert")
        print("PASS | restored the original bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rehearse", action="store_true", help="promote, repeat and revert in a temporary directory")
    parser.add_argument("--missing", action="store_true", help="omit image and leave a misleading example block")
    args = parser.parse_args()
    source = MISSING if args.missing else FIXTURE.read_bytes()
    try:
        if args.rehearse:
            rehearse(source)
        else:
            candidate = render(source, NEXT)
            print("".join(unified_diff(source.decode().splitlines(True), candidate.decode().splitlines(True),
                                       fromfile="values.yaml", tofile="proposed.yaml")), end="")
    except ValueError as exc:
        print(f"REJECT | {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
