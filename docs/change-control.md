# Change Control Process

Every change to `main` after the `v0.0.0` tag follows these steps. The process is lightweight because this is a one-person project, but each step leaves a record the instructor can audit.

## 1. Request

Open a GitHub Issue using the **Feature** or **Defect** template. Each issue names:

- the requirement ID(s) it affects (F1–F18, see `docs/implementation-plan.md` §3), or "process" for tooling and documentation
- the version label (`v1`, `v2`)
- the work package (e.g., `V1-4`), if it is planned work

Defects found during a version's system test are labeled `defect` and say where they were found (e.g., `found-in: v1-system-test`).

## 2. Branch

Cut a branch from an up-to-date `main`:

| Prefix | Use |
|---|---|
| `feature/` | New behavior (`feature/v1-4-edit-transactions`) |
| `fix/` | Defect fixes (`fix/42-budget-boundary`) |
| `docs/` | Documentation only |
| `chore/` | Tooling, dependencies, cleanup |

## 3. Implement and test

Code and its tests land on the same branch. Unit tests sit next to the module they test (`src/**/test_*.py`); integration and system tests live in `tests/`.

## 4. Pull request

Open a PR against `main` using the PR template. It must include:

- the linked issue (`Closes #n`)
- the requirement IDs and work package
- the tests added or changed, and why any existing test changed
- **the local test evidence:** the summary line of `make check` and the commit hash it ran on
- risk impact: which entries in `docs/risks.md` this touches, if any

## 5. Merge gate

There is no CI (decision D19). Before merging, whoever merges:

1. Updates the branch with the latest `main`.
2. Runs `make check` on the final commit. It must pass: all tests green and line coverage of `src/` at least 85% (D22).
3. Confirms the PR records that result.

## 6. Merge

Squash-merge into `main` and delete the branch. `main` is protected: changes arrive only by pull request, with no force pushes.

## 7. Release

A version is released only after its system test passes:

1. Commit the system test report (`docs/vN-system-test-report.md`).
2. Review `docs/risks.md` and record the review.
3. Move the `Unreleased` section of `CHANGELOG.md` under the new version.
4. Tag `vX.Y.Z` on `main` and publish a GitHub Release.

## 8. Freeze

From the start of a version's system test until its tag, only `defect` PRs merge into `main`. Work on the next version waits for the tag.
