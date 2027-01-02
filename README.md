# Personal Finance Tracker

v1 and v2 implementations of a finance tracker application for CISC 594: Software Testing Principles and Techniques.

A standalone Python application for recording income and expenses, categorizing spending, and calculating account balances. The architecture prioritizes testability.

> **Current release: v1.0.0.** v0 (tag `v0.0.0`) is the baseline imported from a CISC 593 team project; see [Acknowledgements](#acknowledgements). v1 and v2 are developed in this repository.

## Documentation

- [Design Document](docs/design.md) — architecture, class diagrams, JSON schema, and design decisions (v0)
- [Development & Test Environment](docs/environment.md): software versions and setup for the app and the tests
- [Risk Register](docs/risks.md); the change control process is under [Development workflow](#development-workflow)

## Requirements

Requirement IDs used in pull requests, tests and the changelog.

| ID | Requirement | Version |
|---|---|---|
| F1 | Record income and expense transactions | v0 |
| F2 | View all transactions | v0 |
| F3 | Show the current balance | v0 |
| F4 | Delete a transaction | v0 |
| F5 | Keep data in local files across restarts | v0 |
| F6 | Validate all input | v0 |
| F7 | Flask JSON API | v0, retired in v1 |
| F8 | Analyze spending: category totals, highest category, monthly trends | v0 |
| F9 | Set a monthly budget per category | v1 |
| F10 | Show budget status: On Track, Warning, Over | v1 |
| F11 | Recurring transactions, monthly and weekly, without duplicates | v1 |
| F12 | Edit a transaction | v1 |
| F13 | Filter by date range | v1 |
| F14 | Local web interface (Streamlit) | v1 |
| F15 | Month-end spending forecast per category, with early budget warnings | v2 |
| F16 | Unusual-transaction detection | v2 |
| F17 | Category suggestions learned from the user's history (stretch) | v2 |
| F18 | Budget recommendations | v2 |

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
2. **Pull request.** A defect found in testing first gets a GitHub issue (what was tested, severity, steps to reproduce, expected and actual result); its fix PR says `Fixes #<issue>`. Use the PR template: name the requirement it affects (F1–F18, see [Requirements](#requirements)), list the tests, and paste the local test result with the commit it ran on. There is no CI, so this is the record that tests passed.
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
