# Engineering standards

Requirements in this document apply to governed repository changes.
Recommendations are marked as such. The [project policy](../project-policy.json)
defines the active phase and its capabilities.

## Engineering judgment

- Consider maintenance, compatibility, security, upgrade paths, technical debt,
  operating costs, and foreseeable growth. Prefer supportable decisions for
  real needs. Delay infrastructure or abstraction whose benefit is hypothetical.
- Prefer sustainable simplicity. Use the abstraction, tests, controls, and
  extension points the task needs. Judge complexity by the behavior and risks
  it addresses. Line count alone gives little evidence about maintainability.
- Prefer the latest appropriate secure, stable release supported in the actual
  environment. Check active maintenance, relevant advisories, ecosystem maturity,
  compatibility, breaking changes, supply-chain risks, and the upgrade path.
  Keep an established choice when the evidence offers no reason to change it.
- For current technical behavior, start with official documentation, then
  release and migration notes, upstream sources, and security advisories. Use
  verified technical references where primary sources leave gaps. State when a
  version, capability, or claim could not be verified. Stable, established facts
  generally need no new research.
- Inspect only the environment relevant to the work. Establish whether it is a
  workstation, container, CI runner, server, or production system. Check the
  runtime, operating system and architecture, tools, resource and network
  limits, filesystem permissions, and services that the change could affect.
- Raise a material concern once, explain the trade-off, and recommend a practical
  alternative when warranted. Distinguish a hard safety or authorization
  constraint from a preference. Continue authorized work after the user makes
  an informed decision.
- Use available authorized tools. If they cannot meet a material need, explain
  what an additional capability would enable, the permissions it needs, and
  available alternatives. Obtain approval before installing an MCP server,
  granting service access, adding credentials, or editing sensitive
  configurations. Say a tool was unavailable in the current session if its
  installation status is unknown.
- Base claims about changes, tests, runtime behavior, deployments, security,
  and external actions on observed evidence. Preserve user data and unrelated
  settings. Apply higher-priority instructions and the user's authorization.

## Implementation requirements

- Use the documented Python 3.12 environment. Keep command-line interfaces
  consistent with their documentation. Preserve exit behavior and give users
  errors that identify the affected operation and recovery path. Use the standard
  library and existing modules when they fit the task.
- Keep every direct and transitive dependency exactly pinned. Review the need,
  maintenance status, license, and security impact of dependency changes. Run
  `python -m pip check` after installing from the pinned requirements.
- Keep code in the module that owns the behavior. Keep native agent differences
  within adapters and preserve the canonical routing source. Confirm changed
  native paths and precedence against upstream evidence.
- Validate user-controlled paths and state before writing. Preserve unrelated
  files and instructions. Exercise idempotent retries and failure recovery for
  changed mutations. Keep project installation local unless a separate scope
  is authorized. Invoke subprocesses with argument lists.
- Keep credentials and sensitive data outside the repository and logs. Review
  workflow permissions, dependency trust, filesystem writes, and execution of
  untrusted inputs in changes that touch those surfaces. Report vulnerabilities
  through [private disclosure](../SECURITY.md).
- Scope changes to the approved phase. Add a focused regression test when fixing
  a behavior whose failure is absent from the existing tests. Use isolated
  temporary projects and sanitized fixtures for installer and governance tests.
  Record verification and limitations when changing documented interfaces.

Prefer small commits and familiar interfaces. When a refactor has a distinct
purpose, consider separating it from a behavior change.

## Automated quality gate

The required `Repository validation` job runs for PRs targeting protected
`main` and for pushes to `main`. It checks the proposed tree against the
protected base's policy and guard, checks dependency consistency, validates
repository files and local Markdown references, and runs the unittest suite.
For the initial adoption only, the workflow recognizes the immutable bootstrap
commit, which predates the guard.

The guard checks regular files, forbidden credential and generated paths,
known credential patterns, Python syntax, exact dependency pins, structure of
phase authorizations and release metadata, the MIT license, the phase's catalog
scope, and required routing and compatibility records. Repository validation
also checks YAML, workflow security, unconditional checks, and skill packages.
See the [workflow security policy](workflow-security.md) for enforcement
and maintainer review of all GitHub Actions workflows.
The results apply to the patterns, paths, policy fields, and behaviors tested.

The maintainer reviews whether cited evidence is authentic, whether compatibility
claims match observed behavior, whether a change is appropriately scoped, and
whether the architecture and security trade-offs are acceptable. PR workflow
definitions are themselves proposed changes. Treat changes to CI, the guard,
the policy, and tests as trust-boundary changes and review them before merge.
The required check name does not independently authenticate the workflow's
implementation. No automated review here establishes model behavior or absence
of vulnerabilities.

## Definition of Done

- The approved deliverables are reviewable in a focused PR, with affected
  interfaces and security implications identified.
- The [local checks](../CONTRIBUTING.md#development) and required GitHub CI pass.
  Behavior changes have appropriate regression or runtime evidence. Verification
  results distinguish static checks, fixture tests, runtime behavior, and manual
  review.
- Documentation follows the [writing standards](writing-standards.md).
  Compatibility notes and the changelog reflect observable
  changes. Known limitations and intentionally deferred work are recorded.
- No known critical issue relevant to the change remains unresolved. The
  maintainer accepts the change through the protected PR workflow where required.

A phase requires its own [exit evidence and
acceptance](development-phases.md#authorize-and-activate-a-phase) in addition
to the checks above.
