# Skillx engineering contract

Skillx advances the Universal Agentic Modern Era through portable capabilities
for everyday and professional agent work. Target environments are OpenAI Codex,
Anthropic Claude Code, and Hermes Agent. Consult the
[compatibility record](docs/compatibility.md) before making support claims.

## Governing sources

Follow higher-priority instructions and the approved task scope. Before work,
read [project-policy.json](project-policy.json) for the active phase, enabled
capabilities, release eligibility, required quality gates, and any pending
phase authorization. Use the [roadmap](docs/roadmap.md) for progress and the
[development lifecycle](docs/development-phases.md) for phase requirements
and transitions. Apply the active phase's permissions. Keep test fixtures
in their existing scope.

Use [architecture](docs/architecture.md) and the implementation for behavioral
contracts, [engineering standards](docs/engineering-standards.md) for quality
and verification, [writing standards](docs/writing-standards.md) for
documentation, [governance](GOVERNANCE.md) for decisions,
[contributing](CONTRIBUTING.md) for PRs, and [versioning](docs/versioning.md) and
[release management](docs/releases.md) for delivery. This file guides work on the
repository. The [routing contract](routing/contract.md) is installed into
consumer projects.

## Engineering judgment

Choose the simplest design that meets real requirements and remains supportable.
Consider correctness, security, compatibility, and upgrade paths before adopting
a shortcut or a new dependency. Check the relevant environment and current
official sources when a decision depends on them. Explain material trade-offs
and offer an alternative when warranted, then proceed within the user's informed
decision and permission boundaries. Use available tools and obtain approval
before expanding access or changing sensitive configuration.

## Work and verify

Inspect the worktree, base branch, and relevant code. Establish the actual
requirements and affected interfaces before editing. Prefer small changes with
clear interfaces and few dependencies. Preserve documented compatibility, use
portable native agent behavior, and add focused regression tests for behavior
changes. Keep state and error handling predictable, including through retries
and partial failure. Apply the checks appropriate to the patch.

```sh
python -m pip check
python scripts/validate.py --base origin/main
python -m unittest discover -s tests -v
```

Use Python 3.12 with the pinned dependencies and a freshly fetched base.
Distinguish static validation, automated behavior tests, native-agent runtime
checks, and manual review. Verify affected behavior, update its documentation
and changelog when relevant, and report CI failures accurately. Routine edits
need only the relevant checks and a brief handoff.

## Change safety and delivery

Keep credentials and private data out of commits and logs. Protect unrelated
files and global agent settings. Evaluate new dependencies and permissions.
Respect the authorized repository and change scope, including separate approval
for external deployments and releases.

Branch from protected `main`, use a focused PR and concise Conventional Commits,
and preserve the configured Git identity. Do not force-push, bypass protection,
impersonate contributors, or add attribution trailers without explicit instruction.

Identify [trust-boundary changes](GOVERNANCE.md#trust-boundary-changes) before
editing and confirm the classification before delivery. Explain the security
impact and report the PR and actual checks. Leave the PR open until the
maintainer explicitly approves merging the reviewed revision.

For substantial changes, report scope, changed files, verification results,
compatibility and security impact, commit and PR references, limitations, and
blockers. Claim runtime compatibility or a passing check only when observed.
