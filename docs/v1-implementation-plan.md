# v1 Implementation Plan: Budgeting and Automation

Status: **Approved** · 2026-12-21 · Target tag: `v1.0.0`

This is the detailed plan for v1. It replaces section 8.1 of the [master plan](implementation-plan.md), which still covers the overall process and v2. Decision numbers (D*n*) refer to the master plan's log.

## 1. Scope

| In v1 | Requirement |
|---|---|
| Monthly budget per category | F9 |
| Budget status: On Track / Warning / Over | F10 |
| Recurring transactions, monthly and weekly | F11 |
| Edit a transaction | F12 |
| Date-range filtering | F13 |
| Streamlit interface, replacing the Flask API (F7) | F14 |

**Not in v1:** user-defined categories, editing or resuming a recurring rule, edit history, multiple accounts or currencies, concurrent use from several devices, demo data, and everything "smart" (v2).

## 2. Confirmed assumptions

Accepted on 2026-12-21 and logged in the master plan as D21–D24.

| # | Decision | Why | Needed by |
|---|---|---|---|
| P1 | New and edited amounts allow at most 2 decimal places. v0 accepts `10.999`. Existing files still load. | Fractions of a cent make budget boundaries confusing. | V1-1 |
| P2 | `make check` runs all tests locally and fails below 85% line coverage of `src/`. Hypothesis is used only for recurring dates and budget status. | You ruled out CI; this keeps one repeatable command to run before merging. | V1-1 |
| P3 | When a date range is applied to budget status, each calendar month the range touches is shown separately and evaluated as a **whole month**. | The proposal says budget status can be scoped to any date range, but limits are monthly (D11). Comparing 10 days of spending with a monthly limit would mislead. | V1-7 |
| P4 | Future-dated transactions stay allowed, as in v0. They count toward the balance and toward their own month's budget. | Keeps v0 behavior. | V1-7 |

## 3. What was checked before planning

The v0 suite was run, and a small Streamlit prototype was built outside this repo (Streamlit 1.68.0, Python 3.13.5).

| Finding | Consequence |
|---|---|
| `streamlit run src/ui/streamlit_app.py` cannot import `src`, because Streamlit adds the script's own folder to the import path. | The entry point is `streamlit_app.py` in the repo root. |
| `AppTest.switch_page()` failed when pages were Python functions and worked when they were files. | Each page is a file in `src/ui/views/`. |
| The first `AppTest` run exceeded the default 3-second timeout. | Tests use a shared helper with a 30-second timeout. |
| The date and data folder can be replaced from a test. | UI tests can run on a fixed date against temporary files. |
| `AppTest` exposes a chart only as a generic element, and does not clear a form after submission even when the app asks for it. | Charts and form clearing are checked by hand. Numbers are also shown as metrics or tables, which tests can read. |
| Streamlit sends usage statistics by default, and sets no address restriction. | v1 turns statistics off and binds to `localhost`. The proposal promises a private, local tool. |
| `main.py` **deletes `data/transactions.json`** when run. | Removed in the first cleanup PR. |
| The real `src/domain/validator.py` has no unit tests (its test file is empty). The 11 validator tests cover an unused duplicate. | V1-1 adds real validator tests. |
| One v0 system test asserts `schema_version == 1`. | It changes deliberately in V1-3, and the PR says so. |

## 4. Required behavior

### Editing (F12)
- All fields except the id can change. Every field is validated before anything is stored, so a failed edit changes nothing.
- An edited recurring transaction keeps its link to its rule, and editing it never causes a duplicate.

### Date ranges (F13)
- Start and end are both optional and both inclusive. A start after the end is rejected.
- The range applies to the transaction list, category totals, highest category, monthly trends, and budget status (P3, D23).
- The current balance is always all-time and is labeled that way. Income, expenses and net are shown for the range.

### Budgets (F9, F10)
- A category has no budget or exactly one. Saving a budget for a category that has one replaces its limit.
- The limit must be greater than zero and applies to every month, past ones included (D11).
- Only expenses count. Spending without a budget is listed as "No budget".
- Status compares exact amounts, never a rounded percentage. For a $100.00 limit:

| Spent | Status |
|---|---|
| $79.99 | On Track |
| $80.00 | Warning |
| $100.00 | Warning |
| $100.01 | Over |

### Recurring transactions (F11)
- The start date sets the schedule: same day of the month, or same weekday. No separate "day" field is needed.
- If a month is too short, its last day is used. Each date is calculated from the original start date, so Jan 31, 2028 gives Feb 29, **Mar 31**, Apr 30.
- Opening the app creates everything due through today. The end date is inclusive.
- A past start date creates all missed occurrences. The user first sees how many ("This will add 6 past transactions") and confirms.
- Cancelling is permanent. The rule creates nothing more, and its existing transactions stay.
- A generated transaction that the user deletes does not come back.

## 5. Design

### Layout

```
streamlit_app.py                 entry point and navigation
.streamlit/config.toml           localhost only, usage statistics off
src/domain/
  categories.py                  the fixed list, in one place (now copied in app.py and main.py)
  clock.py                       Clock, SystemClock, FixedClock
  date_range.py                  DateRange(start, end)
  budget.py                      Budget, BudgetStatus, status rule
  recurring_rule.py              RecurringRule, Frequency, occurrences()
src/application/
  ledger.py                      + update(), list_all(period)
  analyzer.py                    + optional period
  budget_service.py              set, remove, statuses
  recurring_service.py           preview, create, cancel, generate_due
src/repository/                  + budget and recurring-rule interfaces and JSON versions
src/ui/
  services.py                    builds repositories and services
  views/                         dashboard.py, transactions.py, budgets.py, recurring.py
```

### Main interfaces

```python
Ledger.update(txn_id, type, amount, category, description, date) -> Transaction
Ledger.list_all(period: DateRange | None = None) -> list[Transaction]

BudgetService.set_budget(category, limit) -> Budget
BudgetService.remove_budget(category) -> None
BudgetService.statuses(year, month) -> list[BudgetReport]
BudgetService.statuses_for(period: DateRange) -> list[BudgetReport]

occurrences(rule, after, until) -> list[date]          # pure function, no clock or files
RecurringService.preview(rule) -> int
RecurringService.create(...) -> RecurringRule
RecurringService.cancel(rule_id) -> None
RecurringService.generate_due() -> list[Transaction]
```

### Data files

| File | Contents |
|---|---|
| `transactions.json` | Moves to schema 2, adding `source_rule_id` (a rule id or `null`). Schema 1 files still load and are upgraded on the next save. v0 cannot open an upgraded file. |
| `budgets.json` | Schema 1: `category`, `monthly_limit` |
| `recurring_rules.json` | Schema 1: transaction fields plus `frequency`, `start_date`, `end_date`, `cancelled_on`, `last_generated_date` |

New files use v0's safe write (temporary file, then replace). If any file is unreadable, the app shows an error and stops without writing.

### Preventing duplicates and misses

Generating touches two files, so a crash between the two writes could create duplicates if the app relied on `last_generated_date` alone. Two safeguards work together:

1. **Predictable ids.** A generated transaction's id is `uuid5(rule id, occurrence date)`. An id that already exists is skipped.
2. **Write order.** Transactions are saved first, then `last_generated_date`. After a crash, the next run finds the existing ids, skips them, and catches up.

`last_generated_date` is still what stops deleted transactions from returning.

### Streamlit reruns

Streamlit reruns the script on every click. The app reloads its files and rebuilds its services each time, so the screen cannot drift from what is saved. `generate_due()` also runs each time, writing only when something is due. This handles an app left open past midnight, so no "Generate now" button is needed.

## 6. Work packages

Each is one branch and one pull request, in this order. Features ship with their page, so the app is usable after V1-2.

### Setup (finishes Phase 0)
- Add the plans, `docs/risks.md`, `CHANGELOG.md` and the README's development workflow section.
- Add a PR template. Protect `main`: pull request required, no force pushes.
- Give the instructor access.
- Cleanup PR: remove `main.py` and the unused `src/application/validator.py` with its 11 tests.

### V1-1 · Foundations
- **Build:** categories module, `Clock`, `DateRange`, two-decimal rule (P1, D21), pinned `requirements.txt` and `requirements-dev.txt`, `make check` (P2, D22).
- **Test:** every validator rule; range boundaries; no `date.today()` outside `SystemClock`.

### V1-2 · Streamlit shell; retire Flask (F14)
- **Build:** entry point, config, services, Dashboard (balance, totals, trends), Transactions (list, add, delete). Remove the Flask app, its 10 tests and the dependency.
- **Test:** add, delete and invalid input through the UI; unreadable file shows an error and is left unchanged.
- **Note:** each removed Flask test is matched to a replacement in the PR.

### V1-3 · Transaction schema 2
- **Build:** `source_rule_id`; repository `update()`; read schema 1 and 2, write 2.
- **Test:** a real v0 file loads, saves and reloads with identical data; unknown versions are rejected; a failed load never overwrites the file.

### V1-4 · Edit transactions (F12)
- **Build:** `Ledger.update()` and the edit form.
- **Test:** each field; each invalid value leaves memory and file unchanged; unknown id; balance and totals reflect the edit.

### V1-5 · Date-range filtering (F13)
- **Build:** optional range on `Ledger` and `Analyzer`; filter controls.
- **Test:** first and last day, one day, open-ended, empty, reversed; with no range, results match v0.

### V1-6 · Budgets (F9)
- **Build:** budget model, repository, set/remove, Budgets page.
- **Test:** create, replace, remove; invalid limits and categories; reload from disk.

### V1-7 · Budget status (F10)
- **Build:** status rule, monthly reports, dashboard table.
- **Test:** the four boundaries in section 4; income ignored; neighboring months excluded; ranges spanning months (P3, D23). Property: more spending never improves the status.

### V1-8 · Recurring schedule and storage (F11, part 1)
- **Build:** rule model, `occurrences()`, repository.
- **Test:** days 29–31, leap and non-leap years, year end, weekly, end date on and around an occurrence. Properties: dates are unique, ordered and in range; splitting a period in two gives the same dates as one pass.

### V1-9 · Recurring generation and page (F11, part 2)
- **Build:** preview, create, cancel, generate; Recurring page with confirmation step.
- **Test:** run twice; long gap; **failure between the two file writes**; deleted and edited occurrences; cancelled rule; system date moved backward; preview count equals the number created.

### V1-10 · System test and release
See sections 7 and 8. From here, only defect fixes merge until the tag.

**Order:** Setup → V1-1 → V1-2 → V1-3 → V1-4 → V1-5 → V1-6 → V1-7 → V1-8 → V1-9 → V1-10.

## 7. Testing

### Before every merge
There is no CI. Whoever merges:
1. Updates the branch from `main`.
2. Runs `make check`, which must pass.
3. Pastes the summary line and commit hash into the pull request.

GitHub cannot enforce step 2, so the pasted result is the evidence for the instructor.

### v0 regression
v0 has 149 tests. 128 stay, with one changed for schema 2. The other 21 go: 11 test unused code, and 10 test Flask and are replaced by UI tests. The system test report lists all of them.

### System tests
These run through the interface with `AppTest`, on a fixed date and temporary files. The full plan goes in `docs/v1-system-test-plan.md`, **written before the tests are run**.

| ID | Scenario | Covers |
|---|---|---|
| ST-01 | Add income and expenses; list, totals and balance agree | F1–F3, F8, F14 |
| ST-02 | Delete a transaction; still gone after restart | F4, F5 |
| ST-03 | Invalid input shows an error and saves nothing | F6 |
| ST-04 | Open a v0 data file; nothing lost | F5 |
| ST-05 | Edit amount, category and date; all views update | F12 |
| ST-06 | Filter by range, including both boundary days | F13 |
| ST-07 | Create, replace and remove a budget | F9 |
| ST-08 | Spending crosses 80% and 100% | F10 |
| ST-09 | Edit moves spending to another month; both statuses change | F10, F12 |
| ST-10 | Monthly rule from Jan 31 across a leap February | F11 |
| ST-11 | Weekly rule catches up after a long gap | F11 |
| ST-12 | Restart repeatedly; no duplicates | F11 |
| ST-13 | Delete a generated transaction; it does not return | F4, F11 |
| ST-14 | Cancel a rule; nothing new, history kept | F11 |
| ST-15 | Recurring expense pushes a budget to Over | F10, F11 |
| ST-16 | Unreadable data file: clear error, file unchanged | F5, F14 |

**By hand:** charts, form clearing, layout, a real stop and restart, and confirming the app is reachable only from this computer.

## 8. Release checklist
- [ ] ST-01 to ST-16 and the manual checks pass; `make check` is green on the release commit
- [ ] Every requirement maps to a passing test in `docs/v1-system-test-report.md`
- [ ] Every defect found is recorded in the report, either fixed (with a test and its PR) or listed as known
- [ ] Risks reviewed; README, `design.md`, `environment.md` and CHANGELOG updated
- [ ] A fresh clone installs and runs from the README
- [ ] `v1.0.0` tagged and released

## 9. v1 risks

| ID | Risk | Response |
|---|---|---|
| R1 | Duplicate or missed recurring transactions | Predictable ids, write order, crash test, date properties |
| R2 | The schema change damages existing data | Real v0 file as a fixture; a failed load never writes |
| R3 | Editing breaks logic that assumed fixed transactions | v0 regression on every merge; ST-05, ST-09 |
| R4 | Tests depend on the day they run | Injected clock, plus a test that forbids direct use |
| R5 | Streamlit reruns cause stale or repeated actions | Reload from disk each run; build the shell second |
| R11 | Without CI, a merge could skip the tests | `make check` evidence in every pull request; full run before release |
| R12 | Financial data exposed on the network or usage data sent out | Localhost only, statistics off, both checked before release |
