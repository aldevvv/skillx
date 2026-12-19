# Release management

The maintainer authorizes each release separately. Check phase eligibility in
[project policy](../project-policy.json) and choose the version under the
[versioning policy](versioning.md).

## Prepare on protected main

- Review the intended changes, open risks, dependency changes, and security
  findings. Resolve release-blocking findings before proceeding.
- Verify install, update, and remove for affected compatibility surfaces. Record
  agent versions, operating system, installation scope, and observed behavior
  in the compatibility record. Disclose unverified behavior in the release notes
  when it affects users.
- Finalize the changelog and update `release_version` in a release-preparation
  PR. Include migration instructions and compatibility changes where applicable.
- Wait for the required checks, squash-merge through protected `main`, and
  verify the resulting `main` commit passes CI. Tag that exact commit with an
  annotated public version tag after authorization.

## Publish and verify

- Create a GitHub Release from that tag. Include the changelog, supported
  environments, known limitations, and migration and recovery steps. Mark
  alpha, beta, and release candidate builds as prereleases.
- Verify the remote tag resolves to the reviewed commit, that GitHub's source
  download matches it, and that the release title, tag, notes, and prerelease
  flag agree. Smoke-test the documented installation from the downloaded source.

## Recover

Before publication, correct failures through a follow-up PR and validate a new
candidate commit. After publication, treat released tags and archives as
immutable. Document the affected version and advise a verified upgrade or
recovery path. Use protected PRs for fixes or reversions and publish a corrected
version through the same checklist. When installer state changed, verify that
reinstallation or downgrade is safe before recommending it. Coordinate sensitive
disclosure through the [security policy](../SECURITY.md).
