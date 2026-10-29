# Release Checklist

This document outlines the standard procedure for performing a new release
in the photoshare project.

> Versioning: `MAJOR.MINOR.PATCH.BUILD` (e.g. `0.4.0.2`). A build bump
> (`0.4.0.1` -> `0.4.0.2`) is for small fixes/additions on top of a patch
> release; a patch bump (`0.4.0` -> `0.4.0.1`) is for bug fixes; a minor bump
> (`0.3.0` -> `0.4.0`) is for new features.

## Pre-Release Steps

1.  **Review Unreleased Changes**: Run `git log <last-tag>..HEAD --oneline`
    and `git diff <last-tag>..HEAD --stat` to review everything being
    released. Confirm untracked files are intentional (not stray `.venv`,
    `photoshare.db`, etc.).
2.  **Run Tests**: `python -m pytest` (after activating `.venv`). All tests
    that passed on the previous release must still pass. Note any
    pre-existing failures in the release notes if relevant.
3.  **Write Release Notes**: Prepend a user-facing summary to `RELEASE.md`
    under a new `## v<version>` heading. Use `### Features`, `### Bug Fixes`,
    `### Testing`, `### Other` subsections as appropriate. Write in language
    an end user would understand; 2-5 bullets per subsection.
4.  **Bump Version**: Update `version` in `pyproject.toml` to the new
    version. This is a single Python package — there is no separate
    frontend/backend version to bump. (Verify no other files carry a
    version string: `grep -rn "0\.4\.0" pyproject.toml`.)
5.  **Stage and Commit**: `git add` the changed files and commit with a
    descriptive message (e.g. `Release v0.4.0.2`). Keep the release commit
    focused on release artifacts; do not bundle unrelated tooling noise.

## Release Steps

6.  **Tag the Release**: `git tag v<version>` (e.g. `git tag v0.4.0.2`).
7.  **Push the Commit**: `git push origin main`.
8.  **Push the Tag**: `git push origin v<version>`.

## Post-Release Steps

9.  **Verify**: Confirm the tag and commit appear on the remote repository.
10. **Communicate**: Note the new release and its changes to stakeholders.