"""Exercise governance against disposable Git trees and protected-base snapshots."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from policy import GOVERNANCE_FILES, PHASES, POLICY, PolicyError, capabilities, validate
from validate import Invalid, read_yaml, validate_workflow


class GovernanceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-qb", "main")
        for relative in GOVERNANCE_FILES:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        self.base = self.commit()

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.root), "-c", "user.name=Fixture",
             "-c", "user.email=fixture@example.invalid", *args],
            check=True, capture_output=True, text=True,
        ).stdout.strip()

    def commit(self):
        self.git("add", "--all")
        self.git("commit", "-qm", "test: record policy snapshot")
        return self.git("rev-parse", "HEAD")

    def write(self, relative, contents):
        path = self.root / relative
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(contents, encoding="utf-8")

    def update(self, **changes):
        data = json.loads((self.root / POLICY).read_bytes())
        data.update(changes)
        self.write(POLICY, json.dumps(data))

    def phase(self, number):
        phase = PHASES[number - 1]
        skills, releases = capabilities(phase)
        self.update(active_phase=phase, production_skills=skills, release_eligibility=releases)
        self.write("docs/roadmap.md", f"[Active development phase](development-phases.md#{number}-{phase})\n")

    def evidence(self, phase):
        record = {
            "phase": phase,
            "decision": "https://github.com/aldevvv/skillx/pull/1",
            "validation_run": "https://github.com/aldevvv/skillx/actions/runs/1",
        }
        self.write(
            f"docs/decisions/{phase}.md",
            "## Decision\n\nApprove the next phase.\n\n## Exit evidence\n\nReviewed test evidence.\n",
        )
        return record

    def test_documentation_only_change_passes(self):
        readme = self.root / "README.md"
        self.write("README.md", readme.read_text(encoding="utf-8") + "\nEngineering note.\n")
        self.assertEqual(validate(self.root, self.base), "foundation-hardening")

    def test_foundation_code_and_fixture_pass(self):
        self.write("scripts/maintenance.py", '"""Valid foundation maintenance."""\n')
        fixture = ROOT / "tests/fixtures/skills/preserve-focus"
        shutil.copytree(fixture, self.root / fixture.relative_to(ROOT))
        self.assertEqual(validate(self.root, self.base), "foundation-hardening")

    def test_production_catalog_contents_rejected(self):
        self.write("skills/proposed/notes.md", "A proposed catalog package.")
        with self.assertRaisesRegex(PolicyError, r"Production skills prohibited.*skills/proposed/notes.md"):
            validate(self.root, self.base)

    def test_malformed_or_duplicate_policy_rejected(self):
        for content, message in (("{", "Malformed policy"), (
            '{"schema": 1, "schema": 1}', "Duplicate policy key",
        )):
            with self.subTest(message=message):
                self.write(POLICY, content)
                with self.assertRaisesRegex(PolicyError, message):
                    validate(self.root, self.base)

    def test_policy_cannot_weaken_capabilities_or_checks(self):
        for change, error in (
            ({"production_skills": True}, "Phase capability mismatch"),
            ({"release_eligibility": "stable"}, "Phase capability mismatch"),
            ({"quality_gates": ["unit-tests"]}, "Missing quality gates"),
        ):
            with self.subTest(change=change):
                shutil.copyfile(ROOT / POLICY, self.root / POLICY)
                self.update(**change)
                with self.assertRaisesRegex(PolicyError, error):
                    validate(self.root, self.base)

    def test_unauthorized_transition_rejected_by_base_guard(self):
        self.phase(3)
        self.write("scripts/policy.py", "pass\n")
        trusted = self.git("show", f"{self.base}:scripts/policy.py")
        with tempfile.TemporaryDirectory() as temp:
            guard = Path(temp) / "trusted-policy.py"
            guard.write_text(trusted, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-I", str(guard), "--root", str(self.root), "--base", self.base],
                capture_output=True, text=True,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Unauthorized phase transition", result.stderr)

    def test_authorization_and_activation_require_separate_changes(self):
        authorization = self.evidence(PHASES[2])
        self.update(transition_authorization=authorization)
        validate(self.root, self.base)
        self.phase(3)
        self.update(transition_authorization=None)
        with self.assertRaisesRegex(PolicyError, "Unauthorized phase transition"):
            validate(self.root, self.base)
        self.phase(2)
        self.update(transition_authorization=authorization)
        authorized_base = self.commit()
        self.phase(3)
        self.update(transition_authorization=None)
        self.assertEqual(validate(self.root, authorized_base), PHASES[2])
        self.write("docs/decisions/quality-and-reliability.md", "Revised decision.")
        with self.assertRaisesRegex(PolicyError, "Phase evidence changed during activation"):
            validate(self.root, authorized_base)

    def test_activation_cannot_ship_newly_permitted_catalog_contents(self):
        self.phase(4)
        self.update(transition_authorization=self.evidence(PHASES[4]))
        base = self.commit()
        self.phase(5)
        self.update(transition_authorization=None)
        self.write("skills/proposed/notes.md", "Bundled with authorization.")
        with self.assertRaisesRegex(PolicyError, "Production skills prohibited"):
            validate(self.root, base)

    def test_authorization_without_valid_evidence_rejected(self):
        auth = self.evidence(PHASES[2])
        auth["validation_run"] = "https://example.invalid/runs/1"
        self.update(transition_authorization=auth)
        with self.assertRaisesRegex(PolicyError, "Missing phase evidence"):
            validate(self.root, self.base)
        self.update(transition_authorization=self.evidence(PHASES[2]))
        self.write("docs/decisions/quality-and-reliability.md", "Incomplete decision.")
        with self.assertRaisesRegex(PolicyError, "Incomplete phase evidence"):
            validate(self.root, self.base)

    def test_missing_protected_base_fails_closed(self):
        with self.assertRaisesRegex(PolicyError, "Base or index unavailable"):
            validate(self.root, "missing-base")

    def test_invalid_or_premature_project_versions_rejected(self):
        for version, error in (
            ("v0.1.0", "Invalid release version"), ("0.01.0", "Invalid release version"),
            ("0.2.0-rc.01", "Invalid release version"), (1, "Invalid release version"),
            ("0.1.0", "Release ineligible"),
        ):
            with self.subTest(version=version):
                self.update(release_version=version)
                with self.assertRaisesRegex(PolicyError, error):
                    validate(self.root, self.base)
        self.update(release_version=None)
        self.write("CHANGELOG.md", "## Unreleased\n\n## 0.1.0\n")
        with self.assertRaisesRegex(PolicyError, "Release ineligible"):
            validate(self.root, self.base)

    def test_future_pre_release_metadata_must_match_the_changelog(self):
        self.phase(4)
        base = self.commit()
        self.update(release_version="0.3.0-rc.1")
        with self.assertRaisesRegex(PolicyError, "Version and changelog disagree"):
            validate(self.root, base)
        self.write("CHANGELOG.md", "## Unreleased\n\n## 0.3.0-rc.1\n")
        self.assertEqual(validate(self.root, base), PHASES[3])

    def test_roadmap_and_compatibility_records_required(self):
        self.write("docs/roadmap.md", "A stale roadmap.")
        with self.assertRaisesRegex(PolicyError, "Roadmap phase mismatch"):
            validate(self.root, self.base)
        shutil.copyfile(ROOT / "docs/roadmap.md", self.root / "docs/roadmap.md")
        self.write("docs/compatibility.md", "No evidence available.")
        with self.assertRaisesRegex(PolicyError, "Missing compatibility record"):
            validate(self.root, self.base)

    def test_modified_license_and_injected_routing_marker_rejected(self):
        path = self.root / "LICENSE"
        self.write("LICENSE", path.read_text(encoding="utf-8").replace("without restriction", "with restriction"))
        with self.assertRaisesRegex(PolicyError, "MIT license changed"):
            validate(self.root, self.base)
        shutil.copyfile(ROOT / "LICENSE", path)
        self.write("routing/contract.md", "## Skillx routing\n\n<!-- BEGIN SKILLX ROUTING -->\n")
        with self.assertRaisesRegex(PolicyError, "Invalid routing source"):
            validate(self.root, self.base)

    def test_invalid_python_and_unpinned_dependency_rejected(self):
        self.write("scripts/broken.py", "def invalid(\n")
        with self.assertRaisesRegex(PolicyError, r"Python syntax.*scripts/broken.py:1"):
            validate(self.root, self.base)
        (self.root / "scripts/broken.py").unlink()
        self.write("requirements.txt", "PyYAML>=6.0\n")
        with self.assertRaisesRegex(PolicyError, "Unpinned dependency"):
            validate(self.root, self.base)

    def test_credentials_and_generated_files_rejected_without_echoing_content(self):
        fake = "gh" + "p_" + "x" * 36
        self.write("sample.txt", fake)
        with self.assertRaisesRegex(PolicyError, r"Potential credential.*sample.txt") as error:
            validate(self.root, self.base)
        self.assertNotIn(fake, str(error.exception))
        (self.root / "sample.txt").unlink()
        self.write(".env", "placeholder")
        self.git("add", "-f", ".env")
        with self.assertRaisesRegex(PolicyError, r"generated file path.*\.env"):
            validate(self.root, self.base)


class WorkflowTest(unittest.TestCase):
    def workflow(self):
        return read_yaml((ROOT / ".github/workflows/validation.yml").read_text(encoding="utf-8"))

    def test_required_job_passes_workflow_validation(self):
        validate_workflow(self.workflow())

    def test_pr_path_filters_and_skippable_gate_rejected(self):
        workflow = self.workflow()
        workflow["on"]["pull_request"]["paths"] = ["docs/**"]
        with self.assertRaisesRegex(Invalid, "without path filters"):
            validate_workflow(workflow)
        workflow = self.workflow()
        workflow["jobs"]["validate"]["if"] = False
        with self.assertRaisesRegex(Invalid, "must be unconditional"):
            validate_workflow(workflow)

    def test_deleted_tests_or_step_failure_override_rejected(self):
        workflow = self.workflow()
        workflow["jobs"]["validate"]["steps"].pop()
        with self.assertRaisesRegex(Invalid, "validator, and tests in order"):
            validate_workflow(workflow)
        workflow = self.workflow()
        workflow["jobs"]["validate"]["steps"][-1]["continue-on-error"] = True
        with self.assertRaisesRegex(Invalid, "steps must run and fail normally"):
            validate_workflow(workflow)

    def test_candidate_only_workflow_guard_rejected(self):
        workflow = self.workflow()
        guard = next(step for step in workflow["jobs"]["validate"]["steps"] if step.get("id") == "protected-policy")
        guard["run"] = "python scripts/policy.py"
        with self.assertRaisesRegex(Invalid, "execute the protected commit's policy"):
            validate_workflow(workflow)


if __name__ == "__main__":
    unittest.main()
