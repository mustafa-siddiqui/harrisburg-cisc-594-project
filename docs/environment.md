# Development & Test Environment

This document lists the software, with versions, used to develop and test the Personal Finance Tracker. It also gives the steps to set up the application and the test environment on a new machine. The versions are those used for releases `v1.0.0` and `v1.0.1`.

## Software used to develop the application

| Software | Version | Purpose |
|---|---|---|
| Python | 3.13.5 | Implementation language |
| Streamlit | 1.68.0 | User interface (F14). It replaced v0's Flask API. |
| pip | 25.1.1 | Installs the Python packages |
| git | 2.54.0 | Version control |
| GitHub | (hosted service) | Remote repository, pull requests, protected `main` branch, release tags |
| GitHub CLI (`gh`) | 2.108.0 | Opening and updating pull requests from the terminal |
| GNU Make | 3.81 | Runs the `make check` and `make test` commands |

Streamlit installs these libraries itself. They aren't listed in the requirements files, but these are the versions that were installed:

| Library | Version | Used for |
|---|---|---|
| pandas | 3.1.2 | Tables on the pages |
| Altair | 6.4.0 | Charts on the Dashboard |
| NumPy | 2.5.5 | Required by pandas |
| PyArrow | 26.0.1 | Sending tables to the browser |

From the Python standard library: `uuid`, `decimal`, `datetime`, `calendar`, `json`, `os`, `pathlib`, `typing`, `enum`, `abc`, `dataclasses`. These need no installation.

## Software used to test the application

| Software | Version | Purpose |
|---|---|---|
| pytest | 9.2.0 | Runs all automated tests |
| pytest-mock | 3.17.0 | Test doubles in unit tests |
| pytest-cov | 7.1.0 | Measures code coverage for `make check` |
| Hypothesis | 6.173.3 | Property-based tests (recurring schedule, budget status) |
| Streamlit `AppTest` | bundled with Streamlit 1.68.0 | Drives the real pages in the UI and system tests |
| `unittest.mock` | Python standard library | Mocks in unit tests |
| `lsof` | as shipped with macOS | Manual check that the app listens only on this computer |
| Web browser | recorded in the system test report | Manual checks of charts, forms and layout |

Exact package versions are pinned in `requirements.txt` (runtime) and `requirements-dev.txt` (runtime plus test tools).

## Operating systems

| Version | Operating system | Notes |
|---|---|---|
| v1 | macOS 27.3.1 | Development and all testing for `v1.0.0` and `v1.0.1` |
| v0 | macOS 26.5 (Tahoe), and Ubuntu 20.04 on WSL2 | Where the v0 baseline was developed (CISC 593) |

The application has **no dependency on a particular operating system or macOS version**. It needs only Python 3.13 and the pinned packages, and runs in a browser. v0, built from the same code base, ran on macOS 26 and Linux. macOS 27.3.1 is listed only because it is where v1 was tested, not because it is required. Other systems with Python 3.13 are expected to work but were not tested for v1.

## Setting up the application

### Prerequisites
- Python 3.13 (`python3 --version`)
- git

### Install

```bash
git clone https://github.com/mustafa-siddiqui/harrisburg-cisc-594-project.git
cd harrisburg-cisc-594-project
git checkout v1.0.1                   # optional: the exact release

python3 -m venv .venv
source .venv/bin/activate             # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt   # runtime and test tools
```

`.venv/` is excluded from version control. Each machine creates its own.

### Run

```bash
streamlit run streamlit_app.py
```

Then open http://localhost:8501. `.streamlit/config.toml` sets two things:
- The app accepts connections **only from this computer** (`127.0.0.1`).
- Streamlit's **usage statistics are turned off**.

Run the command from the project folder, so that this configuration is picked up.

### Where data is kept
Data is saved in `data/` as three JSON files: `transactions.json`, `budgets.json` and `recurring_rules.json`. Each file is created the first time something is saved to it.

These files hold personal data and are excluded from version control. To start with no data, stop the app and move or delete them.

## Setting up the test environment

The test environment is the installation above. `requirements-dev.txt` already includes every test tool. With the virtual environment active, from the project folder:

```bash
make check          # all tests; fails if coverage of src/ is below 85%
make test           # all tests, no coverage
make test-verbose   # all tests, one line per test

pytest tests/system -v                       # the v1 system tests only
pytest src/domain/test_transaction.py -v     # one file
```

`make` uses `python3` from your `PATH` by default. Without an activated environment, run `make check PYTHON=.venv/bin/python`.

How the tests are organised (`pytest.ini` searches both `src/` and `tests/`):

| Location | Contents |
|---|---|
| `src/**/test_*.py` | Unit tests, next to the code they test |
| `tests/test_system_backend.py` | Integration tests on real files, without the UI |
| `tests/test_ui_*.py` | UI tests written during development |
| `tests/system/` | v1 system tests, one per system test case |
| `tests/fixtures/` | Test data, such as a data file written by v0 |

The tests never touch `data/`. Each UI and system test runs on a fresh temporary folder, with "today" set to a fixed date, so results don't depend on when or where they run. Nothing needs resetting between runs.

## Adding a dependency

Add the package with an exact version (`package==x.y.z`) to `requirements.txt` if the application needs it to run, or to `requirements-dev.txt` if only the tests need it. Then run `pip install -r requirements-dev.txt` and `make check`.

Don't use `pip freeze > requirements.txt`. It would pin every installed package into the runtime file, test tools included.
