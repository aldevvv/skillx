"""Validate Skillx's repository layout, metadata and local documentation links."""

import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml
from markdown_it import MarkdownIt

from catalog import Invalid, catalog, read_skill, read_yaml, tree
from skillx import CONTRACT, END, ROOT, START

CORE_FILES = (
    "AGENTS.md", "README.md", "LICENSE", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md",
    "SECURITY.md", "GOVERNANCE.md", "CHANGELOG.md", ".gitignore", "requirements.txt",
    ".github/CODEOWNERS", ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/ISSUE_TEMPLATE/bug.yml", ".github/ISSUE_TEMPLATE/proposal.yml",
    ".github/ISSUE_TEMPLATE/config.yml", ".github/workflows/validation.yml",
    ".github/dependabot.yml", "docs/architecture.md", "docs/compatibility.md",
    "docs/contributing-skills.md", "docs/installation.md", "docs/roadmap.md",
    "skills/README.md", "routing/contract.md", "scripts/catalog.py",
    "scripts/skillx.py", "scripts/validate.py", "tests/test_skillx.py",
)
MARKDOWN = MarkdownIt("commonmark")
FIXTURES = ROOT / "tests/fixtures/skills"


def markdown_tokens(path):
    content = read_skill(path)[1] if path.name == "SKILL.md" else path.read_text(encoding="utf-8")
    if not content.strip() or "\0" in content:
        raise Invalid(f"invalid Markdown source: {path.relative_to(ROOT)}")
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


def validate_github(files):
    for path in files:
        if path.suffix in (".yaml", ".yml"):
            if not isinstance(read_yaml(path.read_text(encoding="utf-8")), dict):
                raise Invalid(f"expected a YAML mapping: {path.relative_to(ROOT)}")
    workflow = read_yaml((ROOT / ".github/workflows/validation.yml").read_text(encoding="utf-8"))
    if set(workflow["on"]) != {"push", "pull_request"} or workflow["permissions"] != {"contents": "read"}:
        raise Invalid("unexpected validation workflow triggers or privileges")
    for job in workflow["jobs"].values():
        for step in job["steps"]:
            if "uses" in step and not re.fullmatch(r"[^@]+@[a-f0-9]{40}", step["uses"]):
                raise Invalid("workflow actions must use immutable commit SHAs")
    if (ROOT / ".github/CODEOWNERS").read_text(encoding="utf-8").split() != ["*", "@aldevvv"]:
        raise Invalid("expected repository owner in CODEOWNERS")


def main():
    try:
        for name in CORE_FILES:
            path = ROOT / name
            if path.is_symlink() or not path.is_file() or not path.stat().st_size:
                raise Invalid(f"missing or empty project file: {name}")
        published = catalog(ROOT / "skills")
        fixtures = catalog(FIXTURES)
        if published.keys() & fixtures.keys():
            raise Invalid("fixture skills must have names separate from published skills")
        license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        if not license_text.startswith("MIT License\n\nCopyright (c) 2026 aldevvv\n"):
            raise Invalid("expected the MIT License and Skillx copyright")
        contract = CONTRACT.read_bytes()
        if (not contract.startswith(b"## Skillx routing\n") or len(contract) > 1500
                or START in contract or END in contract):
            raise Invalid("expected a concise standalone routing contract")
        files = [ROOT / name for name in CORE_FILES]
        for directory in ("docs", ".github", "routing", "skills", "tests/fixtures"):
            files.extend(path for path in tree(ROOT / directory) if path.is_file())
        validate_github(set(files))
        validate_links(set(files))
    except (OSError, KeyError, ValueError, yaml.YAMLError) as error:
        print(f"validation: {error}", file=sys.stderr)
        return 1
    print(f"Repository validation passed ({len(published)} published skills, {len(fixtures)} fixtures).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
