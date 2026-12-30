"""A local, single-document edit. Only the three image scalars can change."""
from dataclasses import dataclass
import json
import re

import yaml
from yaml.nodes import MappingNode, ScalarNode, SequenceNode
from yaml.tokens import AliasToken, AnchorToken, TagToken


@dataclass(frozen=True)
class Image:
    repository: str
    digest: str
    tag: str

    def __post_init__(self):
        # Restrict the example to a synthetic registry and full commit tags.
        if not re.fullmatch(r"registry\.example\.invalid/workshop/[a-z][a-z0-9-]*", self.repository):
            raise ValueError("use a workshop repository in the demo registry")
        if not re.fullmatch(r"sha256:[a-f0-9]{64}", self.digest):
            raise ValueError("expected a full SHA-256 digest")
        if not re.fullmatch(r"[a-f0-9]{40}", self.tag):
            raise ValueError("expected a full commit tag")


def _mapping(node):
    if not isinstance(node, MappingNode):
        raise ValueError("expected a mapping")
    fields = {}
    for key, value in node.value:
        if not isinstance(key, ScalarNode) or key.tag != "tag:yaml.org,2002:str":
            raise ValueError("use plain string keys without merge directives")
        if key.value in fields:
            raise ValueError("duplicate YAML key")
        fields[key.value] = value
    return fields


def _check_keys(node):
    if isinstance(node, MappingNode):
        for value in _mapping(node).values():
            _check_keys(value)
    elif isinstance(node, SequenceNode):
        for item in node.value:
            _check_keys(item)


def _targets(text):
    try:
        if any(isinstance(t, (AliasToken, AnchorToken, TagToken)) for t in yaml.scan(text, Loader=yaml.SafeLoader)):
            raise ValueError("aliases, anchors and explicit tags are outside this exercise")
        root = yaml.compose(text, Loader=yaml.SafeLoader)
    except yaml.YAMLError:
        raise ValueError("expected one valid YAML document") from None

    _check_keys(root)
    top = _mapping(root)
    if "image" not in top:
        raise ValueError("missing top-level image section")
    fields = _mapping(top["image"])
    result = {}
    for name in ("repository", "digest", "tag"):
        node = fields.get(name)
        if (not isinstance(node, ScalarNode) or node.tag != "tag:yaml.org,2002:str"
                or node.start_mark.line != node.end_mark.line):
            raise ValueError(f"expected a single-line string at image.{name}")
        result[name] = node
    return result


def render(source: bytes, release: Image) -> bytes:
    """Return a reviewed candidate without opening or writing any paths."""
    text = source.decode("utf-8")
    expected = vars(release)
    edits = []
    for key, node in _targets(text).items():
        if node.value != expected[key]:
            edits.append((node.start_mark.index, node.end_mark.index, json.dumps(expected[key])))
    # Work backwards so that earlier positions stay valid. Preserve comments,
    # spacing, line endings and unrelated keys instead of dumping the tree.
    for start, end, value in sorted(edits, reverse=True):
        text = text[:start] + value + text[end:]
    if {key: n.value for key, n in _targets(text).items()} != expected:
        raise ValueError("post-edit image verification failed")
    return text.encode("utf-8")
