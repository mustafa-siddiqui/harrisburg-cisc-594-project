# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.0.1] - 2027-01-01

Fixes the defects found in the v1 system test run on `v1.0.0`.

### Added
- v1 system tests in `tests/system/`: one test per system test case (ST-01 to ST-16), each plan step a pytest subtest, run by `make check`.
- A test that fails if any form uses `clear_on_submit`, which Streamlit's `AppTest` cannot detect.

### Changed
- The shared UI test helpers moved from `tests/conftest.py` to `tests/ui_harness.py`; the fixture is now `ui_harness`.
- Validation errors are checked by their full text in the UI and system tests, not by how they start.
- Defects found in testing get a GitHub issue, and the fix PR references it (README, development workflow).
- Code comments and docstrings no longer cite plan sections, risk IDs or test case numbers.

### Fixed
- The weekly rule confirmation showed the weekday in lowercase ("weekly on friday") (#21).
- The Add transaction and Set budget forms cleared everything after a validation error; they now keep the entered values and clear only after a successful save (#22).
- The error for an amount that isn't a number showed Python's internal exception text; the date-format error did the same (#23).
- The New recurring transaction form kept its values after a rule was created, so pressing Create again made a duplicate rule; it now clears like the other forms (#24).

## [1.0.0] - 2026-12-27

### Added
- Requirement list (README), risk register (`docs/risks.md`), development workflow (README), development and test environment (`docs/environment.md`), and a PR template.
- `make check` merge gate: all tests plus at least 85% line coverage of `src/` (`.coveragerc`).
- `requirements-dev.txt` for test tools (pytest-cov, Hypothesis); all dependencies now pinned.
- `Clock` abstraction (`SystemClock`, `FixedClock`) and a test that forbids reading the system date anywhere else (R4).
- `DateRange` value object for inclusive date filtering (F13).
- `src/domain/categories.py`: the fixed category list in one place.
- Unit tests for the domain `Validator`, which had none in v0.
- Streamlit interface (F14): Dashboard (all-time balance, this month, spending by category, monthly trends) and Transactions (add, list, delete with confirmation). Run with `streamlit run streamlit_app.py`.
- UI system tests using Streamlit `AppTest`, on temporary data and a fixed date.
- Edit a transaction (F12): every field except the id can change; all fields are validated before anything is saved, and a transaction keeps its link to the recurring rule that created it.
- Date-range filter (F13) in the sidebar, shared by all pages: filters the transaction list, category totals, highest category, monthly trends, and a new "selected period" income/expenses/net. The balance stays all-time.
- Budgets (F9): a standing monthly limit per category, set, replaced, or removed on the new Budgets page and saved in `data/budgets.json`.
- Budget status (F10) on the dashboard: On Track below 80% of the limit, Warning from 80% to 100%, Over above 100%, and "No budget" for spending in a category without one. With a date range, every month the range touches is shown in full.
- Recurring transactions (F11), monthly or weekly, with an optional end date, on the new Recurring page. Due transactions are added automatically whenever the app opens or reruns. A past start date shows how many transactions will be added and asks first. Cancelling is permanent and keeps existing transactions; a deleted generated transaction never comes back.
- Streamlit runs on localhost only with usage statistics off (R12).

### Changed
- All repositories share one base interface, `Repository[K, T]` (`get`, `list_all`, `load`, `save`), with its contract written once and checked by shared contract tests. Not-found errors share a `NotFoundError` base.
- The transaction repository uses the shared JSON file code, rejects a second transaction with an existing id (v0 silently overwrote it), and rejects files with duplicate ids or invalid values.
- Transactions are saved in schema version 2, which records `source_rule_id` (the recurring rule that created a transaction, or `null`). Version 1 files still load and are upgraded on the next save; v0 cannot open an upgraded file.
- The transaction repository gains `update()`.
- Amounts entered or edited must have at most 2 decimal places. Existing data files still load.

### Removed
- Flask JSON API (`src/ui/app.py`) and its 10 tests, replaced by the Streamlit interface and its tests.
- `main.py` smoke script, which deleted `data/transactions.json` whenever it ran.
- Unused duplicate validator `src/application/validator.py` and its 11 tests (the application uses `src/domain/validator.py`).

## [0.0.0] - 2026-11-20

### Added
- v0 baseline imported from the CISC 593 project: record, list, and delete transactions; balance; category and monthly analytics; JSON storage; Flask JSON API; 149 tests.
