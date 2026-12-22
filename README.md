# Personal Finance Tracker

v1 and v2 implementations of a finance tracker application for CISC 594: Software Testing Principles and Techniques.

A standalone Python application for recording income and expenses, categorizing spending, and calculating account balances. The architecture prioritizes testability.

> **Current state: v0 baseline.** This code is imported unchanged (apart from this README) from a CISC 593 team project. See [Acknowledgements](#acknowledgements). v1 and v2 are developed in this repository.

## Documentation

- [Design Document](docs/design.md) — architecture, class diagrams, JSON schema, and design decisions

## Setup

### Prerequisites

- Python 3.8 or newer

### Installation

```bash
git clone <repo-url>
cd harrisburg-cisc-594-project
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows, activate the venv with `.venv\Scripts\activate` instead.

### Running the test suite

With the virtual environment activated:

```bash
# Run all unit tests
make test

# Run all unit tests with verbose output
make test-verbose

# Run tests for a single unit with verbose output
pytest src/domain/test_transaction.py -v
```

### Adding dependencies

With the venv activated:

```bash
pip install <package-name>
pip freeze > requirements.txt
```

Commit `requirements.txt` after adding dependencies.

## Development workflow

How changes reach `main` (the change control process):

1. **Issue.** Every change starts as a GitHub issue (feature or defect template) naming the requirement it affects (F1–F18, see the [implementation plan](docs/implementation-plan.md)).
2. **Branch.** Cut from `main` as `feature/…`, `fix/…`, `docs/…` or `chore/…`.
3. **Pull request.** Use the PR template: link the issue, list the tests, and paste the local test result with the commit it ran on. There is no CI, so this is the record that tests passed.
4. **Merge gate.** Before merging, update the branch from `main` and run the full test suite. It must pass.
5. **Merge.** Squash-merge and delete the branch. `main` is protected: pull requests only, no force pushes.
6. **Release.** After a version's system test passes: commit its test report, review the [risk register](docs/risks.md), update `CHANGELOG.md`, then tag `vX.Y.Z`. From the start of system testing until the tag, only defect fixes merge.

## Acknowledgements

The v0 baseline (tag `v0.0.0`) was co-developed in CISC 593 (Software Verification & Validation), Harrisburg University, Late Spring 2026, in the repository `mustafa-siddiqui/personal-finance-tracker-project`. The original team:

| Team Member | Role |
|-------------|------|
| Mustafa Siddiqui | Backend Architect & Developer |
| Owais Adil Mohammed | Core Backend Developer |
| Anas Rais Lnu | Security & UI Specialist |
| Mohd Karim Siddiqui | Reporting & Analytics Developer |
