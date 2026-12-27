# Personal Finance Tracker

v1 and v2 implementations of a finance tracker application for CISC 594: Software Testing Principles and Techniques.

A standalone Python application for recording income and expenses, categorizing spending, and calculating account balances. The architecture prioritizes testability.

> **Current state: v0 baseline.** This code is imported unchanged (apart from this README) from a CISC 593 team project. See [Acknowledgements](#acknowledgements). v1 and v2 are developed in this repository.

## Documentation

- [Design Document](docs/design.md) — architecture, class diagrams, JSON schema, and design decisions (v0)
- [Implementation Plan](docs/implementation-plan.md) and [v1 Plan](docs/v1-implementation-plan.md)
- [Development & Test Environment](docs/environment.md): software versions and setup for the app and the tests
- [Risk Register](docs/risks.md); the change control process is under [Development workflow](#development-workflow)

## Setup

### Prerequisites

- Python 3.13 (developed and tested on 3.13.5)

### Installation

```bash
git clone <repo-url>
cd harrisburg-cisc-594-project
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt   # runtime + test tools
```

On Windows, activate the venv with `.venv\Scripts\activate` instead.

### Running the app

With the virtual environment activated, from the project root:

```bash
streamlit run streamlit_app.py
```

Then open http://localhost:8501. The app is only reachable from this computer, and Streamlit's usage statistics are turned off (`.streamlit/config.toml`). Data is saved in `data/` as JSON.

### Running the test suite

With the virtual environment activated:

```bash
# Merge gate: all tests + coverage of src/ must be at least 85%
make check

# Run all tests without coverage
make test

# Run all tests with verbose output
make test-verbose

# Run tests for a single unit with verbose output
pytest src/domain/test_transaction.py -v
```

### Adding dependencies

With the venv activated:

```bash
pip install <package-name>==<version>
```

Add the pinned version by hand to `requirements.txt` (needed to run the app) or `requirements-dev.txt` (needed only for development and testing), then commit it.

## Development workflow

How changes reach `main` (the change control process):

1. **Branch.** Cut from `main` as `feature/…`, `fix/…`, `docs/…` or `chore/…`.
2. **Pull request.** Use the PR template: name the requirement it affects (F1–F18, see the [implementation plan](docs/implementation-plan.md)), list the tests, and paste the local test result with the commit it ran on. There is no CI, so this is the record that tests passed.
3. **Merge gate.** Before merging, update the branch from `main` and run `make check`. All tests must pass and line coverage of `src/` must be at least 85%.
4. **Merge.** Squash-merge and delete the branch. `main` is protected: pull requests only, no force pushes.
5. **Release.** After a version's system test passes: commit its test report, review the [risk register](docs/risks.md), update `CHANGELOG.md`, then tag `vX.Y.Z`. From the start of system testing until the tag, only defect fixes merge.

## Acknowledgements

The v0 baseline (tag `v0.0.0`) was co-developed in CISC 593 (Software Verification & Validation), Harrisburg University, Late Spring 2026, in the repository `mustafa-siddiqui/personal-finance-tracker-project`. The original team:

| Team Member | Role |
|-------------|------|
| Mustafa Siddiqui | Backend Architect & Developer |
| Owais Adil Mohammed | Core Backend Developer |
| Anas Rais Lnu | Security & UI Specialist |
| Mohd Karim Siddiqui | Reporting & Analytics Developer |
