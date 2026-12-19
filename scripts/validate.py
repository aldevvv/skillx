"""Validate Skillx's repository layout, metadata and local documentation links."""

import argparse
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml
from markdown_it import MarkdownIt

from catalog import Invalid, catalog, read_skill, read_yaml
from policy import checkout_paths, validate as validate_policy
from skillx import CONTRACT, END, ROOT, START
from workflow_security import validate_all, validate_workflow

MARKDOWN = MarkdownIt("commonmark")
FIXTURES = ROOT / "tests/fixtures/skills"


def markdown_tokens(path):
    content = read_skill(path)[1] if path.name == "SKILL.md" else path.read_text(encoding="utf-8")
    for number, line in enumerate(content.split("\n"), 1):
        if re.search(r"[\x00-\x08\x0b-\x1f\x7f]", line):
            raise Invalid(f"{path}:{number}: remove the literal control character from Markdown")
    if not content.strip():
        raise Invalid(f"{path}:1: expected non-empty Markdown")
    return MARKDOWN.parse(content)


def walk_tokens(tokens):
    for token in tokens:
        yield token
        if token.children:
            yield from walk_tokens(token.children)


def headings(tokens):
    slugs = set()
    for first, inline in zip(tokens, tokens[1:]):
        if first.type != "heading_open" or inline.type != "inline":
            continue
        title = "".join(token.content for token in inline.children if token.type in ("text", "code_inline"))
        slug = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
        unique = slug
        suffix = 0
        while unique in slugs:
            suffix += 1
            unique = f"{slug}-{suffix}"
        slugs.add(unique)
    return slugs


def validate_links(files):
    documents = {path: markdown_tokens(path) for path in files if path.suffix == ".md"}
    anchors = {path: headings(tokens) for path, tokens in documents.items()}
    for path, tokens in documents.items():
        for token in walk_tokens(tokens):
            link = token.attrGet("href") if token.type == "link_open" else token.attrGet("src")
            if not link:
                continue
            location = urlsplit(link)
            if location.scheme or location.netloc:
                continue
            link_path = unquote(location.path)
            target = ((path.parent / link_path) if link_path else path).resolve()
            boundary = ROOT
            for catalog_root in (ROOT / "skills", FIXTURES):
                if path.is_relative_to(catalog_root) and path.parent != catalog_root:
                    boundary = catalog_root / path.relative_to(catalog_root).parts[0]
                    break
            if not target.is_relative_to(boundary) or not target.exists():
                raise Invalid(f"broken or out-of-bundle link in {path.relative_to(ROOT)}: {link}")
            if location.fragment and target in anchors and unquote(location.fragment) not in anchors[target]:
                raise Invalid(f"unknown Markdown heading in {path.relative_to(ROOT)}: {link}")


def validate_github(files, root=ROOT, base=None):
    for path in sorted(files):
        if path.suffix in (".yaml", ".yml") and path.parent != root / ".github/workflows":
            data = read_yaml(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise Invalid(f"{path.relative_to(root)}: expected a YAML mapping")
    validate_all(root, base)
    if (root / ".github/CODEOWNERS").read_text(encoding="utf-8").split() != ["*", "@aldevvv"]:
        raise Invalid(".github/CODEOWNERS: retain the repository maintainer as code owner")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=os.environ.get("SKILLX_BASE_REF"), help="compare local changes with a protected base ref, such as origin/main")
    args = parser.parse_args()
    try:
        validate_policy(ROOT, args.base)
        published = catalog(ROOT / "skills")
        fixtures = catalog(FIXTURES)
        if published.keys() & fixtures.keys():
            raise Invalid("fixture skills must have names separate from published skills")
        contract = CONTRACT.read_bytes()
        if (not contract.startswith(b"## Skillx routing\n") or len(contract) > 1500
                or START in contract or END in contract):
            raise Invalid("expected a concise standalone routing contract")
        files = {ROOT / name for name in checkout_paths(ROOT) if (ROOT / name).is_file()}
        validate_github(files, base=args.base)
        validate_links(files)
    except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as error:
        print(f"validation: {error}", file=sys.stderr)
        return 1
    print(f"Repository validation passed ({len(published)} published skills, {len(fixtures)} fixtures).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
