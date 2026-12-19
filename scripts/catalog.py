"""Validate Skillx's portable subset of the Agent Skills format."""

import re
import stat
from pathlib import Path

import yaml


class Invalid(ValueError):
    """An invalid catalog, project or managed installation."""


class UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        keys = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, (str, int, bool)) or key in keys:
                raise Invalid(f"duplicate or unsupported YAML key at {key_node.start_mark}")
            keys.add(key)
        return super().construct_mapping(node, deep=deep)


def read_yaml(content):
    return yaml.load(content, Loader=UniqueKeyLoader)


def valid_name(name):
    return isinstance(name, str) and len(name) <= 64 and re.fullmatch(
        r"[a-z0-9]+(?:-[a-z0-9]+)*", name
    )


def tree(path):
    """Yield regular files and directories, rejecting links and special files."""
    for child in sorted(path.iterdir()):
        mode = child.lstat().st_mode
        if stat.S_ISDIR(mode):
            yield child
            yield from tree(child)
        elif stat.S_ISREG(mode):
            yield child
        else:
            raise Invalid(f"symlink or special file: {child}")


def read_skill(path):
    content = path.read_text(encoding="utf-8")
    lines = content.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise Invalid(f"missing YAML frontmatter: {path}")
    end = lines.index("---", 1)
    try:
        data = read_yaml("\n".join(lines[1:end]))
    except (Invalid, yaml.YAMLError) as error:
        raise Invalid(f"{path}: {error}") from error
    body = "\n".join(lines[end + 1:])
    fields = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
    if not isinstance(data, dict) or data.keys() - fields:
        raise Invalid(f"expected standard Agent Skills fields: {path}")
    name, description = data.get("name"), data.get("description")
    if not valid_name(name) or name != path.parent.name:
        raise Invalid(f"invalid skill name or directory mismatch: {path}")
    if not isinstance(description, str) or not description.strip() or len(description) > 1024:
        raise Invalid(f"expected a description of 1–1024 characters: {path}")
    for field in ("license", "compatibility", "allowed-tools"):
        if field in data and (not isinstance(data[field], str) or not data[field].strip()):
            raise Invalid(f"{field} must be a non-empty string: {path}")
    if len(data.get("compatibility", "")) > 500:
        raise Invalid(f"compatibility exceeds 500 characters: {path}")
    metadata = data.get("metadata", {})
    if not isinstance(metadata, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in metadata.items()
    ):
        raise Invalid(f"metadata must map strings to strings: {path}")
    if not body.strip():
        raise Invalid(f"empty skill instructions: {path}")
    return name, body


def catalog(root: Path):
    if not stat.S_ISDIR(root.lstat().st_mode):
        raise Invalid(f"expected a real catalog directory: {root}")
    skills = {}
    for path in sorted(root.iterdir()):
        mode = path.lstat().st_mode
        if path.name == "README.md" and stat.S_ISREG(mode):
            continue
        if not stat.S_ISDIR(mode):
            raise Invalid(f"expected a real skill directory: {path}")
        entries = list(tree(path))
        if any(entry.name.startswith(".") for entry in entries):
            raise Invalid(f"hidden files and directories cannot be distributed: {path}")
        manifest = path / "SKILL.md"
        if manifest not in entries or not manifest.is_file():
            raise Invalid(f"missing SKILL.md: {path}")
        name, _ = read_skill(manifest)
        if name in skills:
            raise Invalid(f"duplicate skill name: {name}")
        skills[name] = path
    return skills
