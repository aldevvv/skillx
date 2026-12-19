# GitHub Actions security

All workflow files in `.github/workflows/` follow these requirements. Use an
explicit, narrow permissions mapping and prefer GitHub-hosted runners. Pin
external actions and reusable workflows to full commit SHAs. Pin Docker actions
and job or service images by digest. Disable checkout credential persistence.

Put dynamic values in environment variables and quote them as data in the shell,
or access them as data through the action's supported API. Keep GitHub
expressions out of executable script bodies and script inputs. Check that values
remain data when they cross a shell, template, API, or subprocess boundary.
[GitHub secure use reference](https://docs.github.com/en/actions/reference/security/secure-use) ·
[Script injection guidance](https://docs.github.com/en/actions/concepts/security/script-injections)

## Pull requests and elevated workflows

PR, PR review, merge-group, and reusable workflow execution uses hosted runners,
read-only token permissions, and no explicit or inherited credentials or deployment
environments. A reusable workflow can be called from different events, so keep
its interface within this boundary. Review the pinned upstream source and the
inputs supplied to actions and reusable workflows.

Events such as `pull_request_target`, `workflow_run`, and `issue_comment`
can execute with privilege around untrusted contributions. Submit a
specific maintainer review for these events and for workflows using write scopes,
credentials, deployment environments, or nonstandard runner selection. Prefer
separate read-only build and trusted maintenance workflows when their inputs or
permissions differ. For sensitive events, the validator rejects checkout overrides
and known artifact and cache actions. A reviewed metadata-only handler can
operate without checking out or executing PR code.
[GitHub workflow events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)

For an exception that the validator permits with approval, record the exact
workflow revision in `docs/decisions/workflow-security.json` through a separate
PR first. Use the repository-relative workflow path as the object key and give
it `sha256` (the SHA-256 digest of the workflow file), `reason` (the operational
need and trust boundary), and `review` (the Skillx PR URL documenting the review).
The workflow PR can rely only on a record already on protected `main` that matches
its exact workflow bytes. A revised workflow needs a fresh review. Inspect the
trigger, identity, runner, credentials, permissions, input provenance, artifacts,
and all code the workflow invokes during that review.

The workflow exception record governs the specific configuration CI can accept.
Changes to workflow trust or to the exception mechanism also follow the
[trust-boundary merge approval procedure](../GOVERNANCE.md#trust-boundary-changes).

## Enforcement boundary

`Repository validation` checks workflows using code and dependency pins from
the protected base before installing candidate dependencies. The first adoption
uses the reviewed candidate checker only against the named pre-adoption commit.
The candidate validator also runs its checks. A PR with a weakened copy of the
checker still faces the protected-base checker. The original protected policy
continues to control phase changes.

Static validation checks selected workflow structure and known combinations.
It cannot prove what arbitrary shell scripts, actions, reusable workflows, or
downloaded data will do. Maintainers must verify that workflows avoid executing
contributor code with sensitive credentials and review changes to workflow
definitions, referenced local code, checks, and trust bootstraps. A named
required check does not independently authenticate its workflow definition.
[GitHub workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
