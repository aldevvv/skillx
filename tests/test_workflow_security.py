"""Exercise workflow and documentation validation on disposable trees."""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from catalog import Invalid
from validate import markdown_tokens
from workflow_security import REQUIRED, REVIEWS, validate_all

WORKFLOW = ".github/workflows/check.yml"
SHA = "a" * 40
SAFE = """on: [pull_request, workflow_dispatch]
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - env:
          TITLE: ${{ github.event.pull_request.title }}
        run: printf '%s\\n' "$TITLE"
"""
REVIEWED = """'on': pull_request_target
permissions:
  pull-requests: write
jobs:
  metadata:
    runs-on: ubuntu-latest
    steps:
      - env:
          NUMBER: ${{ github.event.pull_request.number }}
        run: printf '%s\\n' "$NUMBER"
"""


class RepositoryWorkflowTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / REQUIRED).parent.mkdir(parents=True)
        shutil.copyfile(ROOT / REQUIRED, self.root / REQUIRED)
        self.git("init", "-qb", "main")

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.root), "-c", "user.name=Fixture",
             "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false", *args],
            check=True, capture_output=True, text=True,
        ).stdout.strip()

    def commit(self):
        self.git("add", "--all")
        self.git("commit", "-qm", "test: record workflow review")
        return self.git("rev-parse", "HEAD")

    def write(self, contents, path=WORKFLOW):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(contents, encoding="utf-8")

    def review(self, contents, path=WORKFLOW):
        record = {
            path: {
                "sha256": hashlib.sha256(contents.encode()).hexdigest(),
                "reason": "Record PR metadata without checking out contributor code.",
                "review": "https://github.com/aldevvv/skillx/pull/1",
            },
        }
        self.write(json.dumps(record), REVIEWS)

    def test_existing_gate_and_new_read_only_workflow_pass(self):
        validate_all(self.root)
        self.write(SAFE)
        validate_all(self.root)

    def test_pinned_action_and_read_only_reusable_workflow_pass(self):
        self.write("""'on': workflow_call
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - run: python --version
""", ".github/workflows/shared.yaml")
        self.write(f"""on: pull_request
permissions:
  contents: read
jobs:
  shared:
    uses: ./.github/workflows/shared.yaml
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{SHA}
        with:
          persist-credentials: false
""")
        validate_all(self.root)

    def test_unpinned_external_action_and_reusable_workflow_fail(self):
        for reference in (
            SAFE.replace('run: printf \'%s\\n\' "$TITLE"', "uses: actions/checkout@v7"),
            """on: pull_request
permissions: {}
jobs:
  shared:
    uses: someone/repo/.github/workflows/build.yml@main
""",
        ):
            with self.subTest(reference=reference):
                self.write(reference)
                with self.assertRaisesRegex(Invalid, r"check.yml.*full commit SHA"):
                    validate_all(self.root)

    def test_permissions_must_be_explicit_and_minimal(self):
        for contents, message in (
            (SAFE.replace("permissions:\n  contents: read\n", ""), "expected a mapping"),
            (SAFE.replace("permissions:\n  contents: read", "permissions: write-all"), "expected a mapping"),
            (SAFE.replace("contents: read", "contents: write"), "untrusted jobs"),
            (SAFE.replace("runs-on: ubuntu-latest", "permissions:\n      id-token: write\n    runs-on: ubuntu-latest"), "untrusted jobs"),
        ):
            with self.subTest(contents=contents):
                self.write(contents)
                with self.assertRaisesRegex(Invalid, message):
                    validate_all(self.root)

    def test_pr_credentials_runner_and_reusable_inheritance_fail(self):
        examples = (
            SAFE.replace("github.event.pull_request.title", "toJSON(secrets)"),
            SAFE.replace("github.event.pull_request.title", "github['token']"),
            SAFE.replace("[pull_request, workflow_dispatch]", "pull_request_review").replace(
                "contents: read", "contents: write",
            ),
            SAFE.replace("runs-on: ubuntu-latest", "runs-on: self-hosted"),
            SAFE.replace("runs-on: ubuntu-latest", "environment: production\n    runs-on: ubuntu-latest"),
            f"""on: pull_request
permissions: {{}}
jobs:
  shared:
    uses: someone/repo/.github/workflows/build.yml@{SHA}
    secrets: inherit
""",
        )
        for contents in examples:
            with self.subTest(contents=contents):
                self.write(contents)
                with self.assertRaisesRegex(Invalid, "untrusted jobs"):
                    validate_all(self.root)

    def test_checkout_must_disable_persistence(self):
        self.write(SAFE.replace('run: printf \'%s\\n\' "$TITLE"', f"uses: actions/checkout@{SHA}"))
        with self.assertRaisesRegex(Invalid, "persist-credentials"):
            validate_all(self.root)

    def test_dynamic_expression_in_script_text_fails(self):
        self.write(SAFE.replace('"$TITLE"', '"${{ github.event.pull_request.title }}"'))
        with self.assertRaisesRegex(Invalid, "interpolating executable source"):
            validate_all(self.root)
        self.write(f"""on: pull_request
permissions: {{}}
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/github-script@{SHA}
        with:
          script: core.info('${{{{ github.event.pull_request.title }}}}')
""")
        with self.assertRaisesRegex(Invalid, "interpolating executable source"):
            validate_all(self.root)

    def test_privileged_approval_must_preexist_and_match_exact_revision(self):
        base = self.commit()
        self.review(REVIEWED)
        self.write(REVIEWED)
        with self.assertRaisesRegex(Invalid, "approval on the protected base"):
            validate_all(self.root, base)
        (self.root / WORKFLOW).unlink()
        reviewed_base = self.commit()
        self.write(REVIEWED)
        validate_all(self.root, reviewed_base)
        self.write(REVIEWED + "\n# Change after review\n")
        with self.assertRaisesRegex(Invalid, "approval on the protected base"):
            validate_all(self.root, reviewed_base)

    def test_review_cannot_authorize_candidate_checkout_or_artifacts(self):
        for event, step, message in (
            ("pull_request_target", f"""uses: actions/checkout@{SHA}
        with:
          persist-credentials: false
          ref: ${{{{ github.event.pull_request.head.sha }}}}""", "default checkout"),
            ("workflow_run", f"uses: actions/download-artifact@{SHA}", "artifact and cache"),
        ):
            with self.subTest(event=event):
                workflow = REVIEWED.replace("pull_request_target", event).replace(
                    'run: printf \'%s\\n\' "$NUMBER"', step,
                )
                if event == "workflow_run":
                    workflow = workflow.replace("'on': workflow_run", "'on':\n  workflow_run:\n    workflows: [Validation]\n    types: [completed]")
                self.review(workflow)
                base = self.commit()
                self.write(workflow)
                with self.assertRaisesRegex(Invalid, message):
                    validate_all(self.root, base)
                (self.root / WORKFLOW).unlink()

    def test_required_gate_overrides_and_name_collision_fail(self):
        required = (self.root / REQUIRED).read_text(encoding="utf-8")
        self.write(required.replace("timeout-minutes: 5", "timeout-minutes: 5\n    env: {PATH: /tmp}"), REQUIRED)
        with self.assertRaisesRegex(Invalid, "must be unconditional"):
            validate_all(self.root)
        self.write(required, REQUIRED)
        self.write(SAFE.replace("    runs-on:", "    name: Repository validation\n    runs-on:"))
        with self.assertRaisesRegex(Invalid, "reserve 'Repository validation'"):
            validate_all(self.root)

    def test_review_required_for_changes_to_protected_gate_shell(self):
        base = self.commit()
        required = (self.root / REQUIRED).read_text(encoding="utf-8")
        self.write(required.replace('          trusted=$(mktemp', '          true\n          trusted=$(mktemp'), REQUIRED)
        with self.assertRaisesRegex(Invalid, "approval on the protected base"):
            validate_all(self.root, base)

    def test_protected_bootstrap_rejects_nonisolated_dependency_install(self):
        required = (self.root / REQUIRED).read_text(encoding="utf-8")
        self.write(required.replace('python" -I -m pip install', 'python" -m pip install'), REQUIRED)
        with self.assertRaisesRegex(Invalid, "isolated, protected dependencies"):
            validate_all(self.root)

    def test_protected_checker_ignores_candidate_checker_rewrite(self):
        base = self.commit()
        self.write("pass\n", "scripts/workflow_security.py")
        self.write(SAFE.replace("contents: read", "contents: write"))
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-c",
             'import runpy, sys; sys.path.insert(0, sys.argv.pop(1)); runpy.run_module("workflow_security", run_name="__main__")',
             str(ROOT / "scripts"), "--root", str(self.root), "--base", base],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("check.yml: untrusted jobs", result.stderr)

    def test_malformed_workflow_reports_file_and_line(self):
        self.write("on: pull_request\npermissions: [\njobs: unexpected\n")
        with self.assertRaisesRegex(Invalid, r"check\.yml:\d+: invalid workflow YAML"):
            validate_all(self.root)
        self.write(SAFE + "\npermissions: {}\n")
        with self.assertRaisesRegex(Invalid, r"check\.yml: invalid workflow YAML mapping or duplicate key"):
            validate_all(self.root)


class MarkdownWritingTest(unittest.TestCase):
    def test_technical_punctuation_is_parsed_without_changes(self):
        content = (
            "# Verification\n\nResult: expected. Use `key:value; x—y`.\n\n"
            "[example](https://example.com/api:a?x=1;y=2)\n\n"
            "> A quotation—punctuation preserved.\n\n"
            "```yaml\na: b—c\n```\n"
        )
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.md"
            path.write_text(content, encoding="utf-8")
            tokens = markdown_tokens(path)
            self.assertTrue(any(token.type == "fence" and token.content == "a: b—c\n" for token in tokens))
            self.assertEqual(path.read_text(encoding="utf-8"), content)

    def test_markdown_control_character_has_line_diagnostic(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.md"
            path.write_text("# Heading\n\nBroken\x00 line.\n", encoding="utf-8")
            with self.assertRaisesRegex(Invalid, r"sample\.md:3: remove the literal control character"):
                markdown_tokens(path)


if __name__ == "__main__":
    unittest.main()
