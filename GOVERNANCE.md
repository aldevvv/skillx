# Governance

Skillx is maintained by [@aldevvv](https://github.com/aldevvv), who is responsible
for project direction, review, moderation, and security response. Contributors
can propose changes in issues and submit pull requests. Significant design
decisions should be recorded in the affected documentation along with their
trade-offs.

Use pull requests to change protected `main`. The maintainer reviews scope,
correctness, portability, and security. Use GitHub's squash workflow after the
required check passes and any applicable approval is recorded.

The [project policy](project-policy.json) defines active machine-readable limits.
The [development lifecycle](docs/development-phases.md) defines milestones
and the separate authorization and activation decisions. [Engineering
standards](docs/engineering-standards.md) define acceptance and the division
between automated checks and maintainer review. The maintainer separately
authorizes publication under the [release process](docs/releases.md).
Document changes to maintainership or decision-making here.

## Trust-boundary changes

A change is security-sensitive when it materially changes who can authorize an
operation, which code or data CI trusts, which checks gate a merge, or what
the installer or automation can access or modify. Classify by effect, including
policy wording that changes permissions or approval requirements. Ordinary
explanatory edits that leave those boundaries intact follow the regular PR
process.

| Boundary | Examples |
| --- | --- |
| Workflow execution and privileged inputs | Changes to workflow triggers, executable steps, reusable code, runners, token permissions, credentials, secrets, or the workflow exception process in [workflow security](docs/workflow-security.md). |
| Required CI and protected-base validation | Changes to `Repository validation`, base selection, trusted dependency bootstrapping, policy or workflow security validators, or regression tests that change what the gate accepts. Includes relevant changes to `.github/workflows/`, `requirements.txt`, and validator code in `scripts/`. |
| Repository and phase permissions | Changes to branch protection, rulesets, code ownership, or active capabilities and transition authorization in `project-policy.json`. Repository settings require separate authorization for the settings operation. |
| Installer and agent authority | Changes to installer path or state safety, handling of credentials or sensitive configuration, or contributor and agent instructions that govern automated repository changes. |

### Agent delivery and approval

1. Identify affected boundaries before implementation and explain the security
   implications. Recheck the classification against the final diff.
2. Implement and validate the authorized work. Commit and push it on a feature
   branch, then open a PR against protected `main`.
3. Report the PR URL, the changed boundaries, and the actual check results.
   Leave the PR open pending explicit maintainer approval to merge.
4. Merge only after the required check passes and the maintainer explicitly
   approves merging the reviewed revision. Use a maintainer-authored PR review
   or comment that identifies the approved head. If the head changes, obtain
   approval for the new revision.

Keep auto-merge disabled while approval is pending. An implementation request,
green CI, an agent's own assessment, or use of a maintainer account does not
grant merge approval. Record only approval actually given by the maintainer.

### Enforcement

The active ruleset requires a PR and a passing `Repository validation` check,
with zero mandatory approving reviews. Explicit maintainer approval is a
repository procedure. These instructions cannot enforce a GitHub review or
prevent a technically permitted merge. Independent GitHub-enforced review or
verification of trust-sensitive changes is a possible future improvement
subject to platform support and a workable solo-maintainer process.
[Active ruleset](https://github.com/aldevvv/skillx/rules/29986920) ·
[GitHub ruleset documentation](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#require-a-pull-request-before-merging)
