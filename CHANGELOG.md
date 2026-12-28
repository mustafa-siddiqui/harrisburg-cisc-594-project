# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed
- The requirement list (F1–F18) is now in the README.

### Removed
- Internal planning documents.

## [1.0.0] - 2026-12-26

### Added
- Risk register (`docs/risks.md`), development workflow (README), and a PR template.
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
