# Engineering standards

Requirements in this document apply to governed repository changes.
Recommendations are marked as such. The [project policy](../project-policy.json)
defines the active phase and its capabilities.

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
also checks YAML, pinned actions, unconditional checks, and skill packages.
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
- Documentation, compatibility notes, and the changelog reflect observable
  changes. Known limitations and intentionally deferred work are recorded.
- No known critical issue relevant to the change remains unresolved. The
  maintainer accepts the change through the protected PR workflow where required.

A phase requires its own [exit evidence and
acceptance](development-phases.md#authorize-and-activate-a-phase) in addition
to the checks above.
