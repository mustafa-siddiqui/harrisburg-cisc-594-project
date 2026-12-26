# v1 System Test Plan — Personal Finance Tracker

| | |
|---|---|
| Version under test | v1 release candidate (target tag `v1.0.0`) |
| Plan date | 2026-12-25 |
| Author and tester | Mustafa Siddiqui |
| Status | Draft, to be approved before execution |
| Related documents | `docs/v1-implementation-plan.md` (§4 required behavior, §7 testing), `docs/risks.md`, `docs/environment.md` |
| Results go in | `docs/v1-system-test-report.md` |

## 1. Purpose

This plan defines the system tests that decide whether v1 can be released. Unit and integration tests check classes on their own. System tests check the finished application **through its user interface**, with real data files, the way a user would use it.

The plan is written and committed **before** any system test is run. Expected results are fixed here, from the requirements and the v1 plan, not from what the code happens to do. If a result differs from this plan, that is a defect, or a mistake in the plan that is corrected and recorded in the report. It is never quietly changed to match.

## 2. Scope

### In scope

| Requirement | Description | Test cases |
|---|---|---|
| F1 | Record income and expense transactions | ST-01, ST-03 |
| F2 | View all transactions | ST-01, ST-02 |
| F3 | Current balance | ST-01, ST-05, ST-06 |
| F4 | Delete a transaction | ST-02, ST-13 |
| F5 | Data persists in local files across restarts | ST-02, ST-04, ST-07, ST-16, M-04 |
| F6 | Input validation | ST-03 |
| F8 | Spending analysis: category totals, highest category, monthly trends | ST-01, ST-05, ST-06 |
| F9 | Monthly category budgets | ST-07 |
| F10 | Budget status: On Track, Warning, Over | ST-08, ST-09, ST-15 |
| F11 | Recurring transactions, monthly and weekly | ST-10 to ST-15 |
| F12 | Edit a transaction | ST-05, ST-09 |
| F13 | Date-range filtering | ST-06, ST-09 |
| F14 | Streamlit interface, local only | All ST cases, M-01 to M-08 |

F7 (the v0 Flask API) was retired in v1 (decision D4) and is not tested.

### Out of scope

- Performance and load. The app has one user and small files.
- Several browser tabs or devices writing at the same time. v1 assumes one user at a time (design limitation).
- Browser compatibility beyond one current desktop browser.
- v2 features (forecasts, anomaly detection, recommendations).

## 3. Approach

### Two ways of testing

1. **Automated system tests (ST-01 to ST-16).** Each case is a script that drives the real pages with Streamlit's `AppTest`. It types into the same widgets, clicks the same buttons and reads the same tables, messages and figures a user sees. The real services and JSON repositories run underneath against a fresh temporary data folder. Only two things are replaced: the data folder location, and the clock ("today"). That way every run is repeatable and date-dependent cases can move time forward.
2. **Manual checks (M-01 to M-08).** These cover what `AppTest` cannot see: charts, form clearing, layout, a real server stop and restart, network binding, and installing from a fresh clone.

### Independence from development tests

During development, each feature got UI tests in `tests/test_ui_*.py`. Those tests were written alongside the code. The system tests in this plan are written separately, **from this document**, in one file, `tests/system/test_v1_system.py`, with one test function per case (`test_st01_…` to `test_st16_…`). Each function follows its case's steps in order and checks every expected result listed. The development tests are supporting evidence only: they don't count as system test results.

### Test data

All test data is listed in each case. Unless a case says otherwise:

- **Today is Friday, 2026-05-15.**
- Each case starts with an **empty data folder**.
- "Restart" means a new app session reading the same folder: nothing is carried over in memory or session state.
- Amounts are shown as the app formats them: `$1,234.50`, with expenses negative in lists (`-$42.50`).

ST-04 uses `tests/fixtures/v0_transactions.json`, a data file written by the v0 application.

## 4. Environment

| Item | Value |
|---|---|
| OS | macOS (Tahoe), as in `docs/environment.md` |
| Python | 3.13.5, in the project's `.venv` |
| Streamlit | 1.68.0 (includes `AppTest`) |
| pytest / pytest-cov / Hypothesis | 9.2.0 / 7.1.0 / 6.173.3 |
| Browser (manual checks) | One current desktop browser |
| Code under test | The `main` commit after all v1 work packages are merged. The report records the exact hash. |

## 5. Entry and exit criteria

### Entry (all must hold before execution starts)

1. V1-3 to V1-9 are merged into `main`.
2. `make check` passes on that commit (all tests, coverage at least 85%).
3. This plan is committed to `main`.

### Exit (all must hold to release `v1.0.0`)

1. ST-01 to ST-16 and M-01 to M-08 have all passed on the same commit.
2. `make check` passes on that commit.
3. No High or Medium defect is open. Low defects may stay open if the report lists them as known issues.
4. Every requirement in §2 maps to at least one passing case.

### Pass and fail

A case **passes** only if every expected result in it holds. A case **fails** if any one doesn't hold, if the app shows an unexpected exception, or if a data file ends up different from what the case expects. A case that can't be run is **blocked** and counts as not passed.

## 6. Defects

Each defect found gets an ID (`DEF-n`) in the report, with the case, steps, expected and actual result, and severity:

| Severity | Meaning | Examples |
|---|---|---|
| High | Wrong money, lost or damaged data, or the app can't be used | A wrong balance or budget status; a duplicate or missing recurring transaction; a file overwritten after a failed load; a crash on valid input |
| Medium | A feature works wrongly, but there's a workaround and no data is lost | A wrong label or heading; a filter not applied to one section |
| Low | Cosmetic | Wording, alignment, number formatting that's still correct |

A fix goes through a normal pull request, with a test that would have caught the defect. After a fix, the failed case is rerun, and then **all** cases are rerun on the final commit, since a fix can break something else.

## 7. Test cases

Each case lists its requirements, setup, steps and expected results. "Error starts with" means the red error message begins with that text.

---

### ST-01 · Add income and expenses; list, totals and balance agree
**Covers:** F1, F2, F3, F8, F14 · **Setup:** empty data folder.

**Steps**
1. On Transactions, add these four, one at a time:

   | Type | Amount | Category | Description | Date |
   |---|---|---|---|---|
   | income | 3000.00 | salary | May paycheck | 2026-05-01 |
   | expense | 1200.00 | housing | Rent | 2026-05-02 |
   | expense | 42.50 | food | Groceries | 2026-05-03 |
   | expense | 57.50 | food | Dinner | 2026-04-20 |

2. Read the transaction list.
3. Open the Dashboard.

**Expected**
- Each add shows a success message, e.g. "Added: 2026-05-03 · food · Groceries · -$42.50".
- The list heading reads "All transactions (4)". Rows are newest first (05-03, 05-02, 05-01, 04-20), and the amounts read `-$42.50`, `-$1,200.00`, `$3,000.00`, `-$57.50`.
- Dashboard, "Balance (all time)": **$1,700.00**.
- "This month (May 2026)": Income $3,000.00, Expenses $1,242.50, Net $1,757.50.
- "Spending by category (all time)": housing $1,200.00, then food $100.00. Highest spending category: housing.
- "Monthly trends": 2026-04 Income $0.00 / Expenses $57.50 / Net -$57.50; 2026-05 Income $3,000.00 / Expenses $1,242.50 / Net $1,757.50.
- `transactions.json` holds exactly 4 transactions.

---

### ST-02 · Delete a transaction; still gone after restart
**Covers:** F2, F4, F5 · **Setup:** the four transactions from ST-01.

**Steps**
1. On Transactions, choose "2026-05-03 · food · Groceries · -$42.50" and click Delete **without** ticking the confirmation box.
2. Tick "I understand deleting cannot be undone" and click Delete.
3. Restart the app and open Transactions, then the Dashboard.

**Expected**
- Step 1: the warning "Tick the confirmation box to delete." appears, and there are still 4 transactions on screen and on disk.
- Step 2: the success message "Deleted: 2026-05-03 · food · Groceries · -$42.50" appears, and the heading reads "All transactions (3)".
- Step 3: there are still 3 transactions and Groceries is absent. Balance (all time) is **$1,742.50**.

---

### ST-03 · Invalid input shows an error and saves nothing
**Covers:** F1, F6 · **Setup:** empty data folder, except where noted.

**Steps and expected:** for each row, submit the form with that input (other fields valid) and check the error message. After each row, the relevant data file must be unchanged (or still absent) and no success message shown.

| # | Form | Input | Error starts with |
|---|---|---|---|
| a | Add transaction | amount empty | "Amount: must not be empty" |
| b | Add transaction | amount `abc` | "Amount: not a valid decimal" |
| c | Add transaction | amount `0` | "Amount: must be greater than zero" |
| d | Add transaction | amount `-5` | "Amount: must be greater than zero" |
| e | Add transaction | amount `10.999` | "Amount: must have at most 2 decimal places" |
| f | Add transaction | amount `NaN` | "Amount: must be a finite number" |
| g | Add transaction | description of spaces only | "Description: must not be empty" |
| h | Edit transaction (one existing expense of $50.00) | amount `3.141` | "Amount: must have at most 2 decimal places" |
| i | Set budget | limit `0` | "Monthly limit: must be greater than zero" |
| j | New recurring transaction | start 2026-06-01, end 2026-05-31 | "End date: must not be before the start date" |

Also, for row h, the stored transaction still has amount $50.00.

---

### ST-04 · Open a v0 data file; nothing is lost
**Covers:** F5 (risk R2) · **Setup:** copy `tests/fixtures/v0_transactions.json` to the data folder as `transactions.json` (schema version 1, four transactions).

**Steps**
1. Open Transactions, then the Dashboard.
2. Compare the file with the original.
3. Add expense 5.00, food, "Coffee", 2026-05-15.
4. Read the file.

**Expected**
- Step 1: 4 rows, no error. The amounts include `$2,500.00`, `-$42.50` (twice) and `-$999,999,999,999.99`. Balance (all time) is **-$999,999,997,584.99**.
- Step 2: the file is byte-for-byte unchanged. Opening the app doesn't rewrite it.
- Step 4: `schema_version` is 2 and there are 5 transactions. The original 4 keep their ids, types, amounts, categories, descriptions and dates exactly, with `source_rule_id` null.

---

### ST-05 · Edit amount, category and date; all views update
**Covers:** F3, F8, F12 · **Setup:** income 1000.00 salary "Pay" 2026-05-01; expense 50.00 food "Dinner" 2026-05-10.

**Steps**
1. On Transactions, choose Dinner. Check that the edit form shows its current values.
2. Change the amount to 75.50, category to entertainment, description to Concert, and date to 2026-04-20. Click "Save changes".
3. Open the Dashboard.
4. Restart and repeat steps 1 (list only) and 3.

**Expected**
- Step 1: the form shows expense, 50.00, food, Dinner, 2026-05-10.
- Step 2: the success message "Saved: 2026-04-20 · entertainment · Concert · -$75.50" appears. The list still has 2 rows, and Dinner is gone. On disk there are still 2 transactions, and the edited one keeps its original id.
- Step 3: Balance (all time) is $924.50. This month's Expenses are $0.00. Spending by category shows only entertainment $75.50. Trends show 2026-04 Expenses $75.50 and 2026-05 Expenses $0.00.
- Step 4: same as steps 2 and 3.

---

### ST-06 · Filter by a date range, including both boundary days
**Covers:** F3, F8, F13 · **Setup:**

| Type | Amount | Category | Description | Date |
|---|---|---|---|---|
| expense | 10.00 | food | April 30 | 2026-04-30 |
| expense | 20.00 | food | May 1 | 2026-05-01 |
| income | 500.00 | salary | May 15 | 2026-05-15 |
| expense | 30.00 | housing | May 31 | 2026-05-31 |
| expense | 40.00 | housing | June 1 | 2026-06-01 |

**Steps**
1. Open Transactions. The filter is off.
2. Tick "Limit to a date range". Check the default dates, then set From 2026-05-01 and To 2026-05-31.
3. Switch to the Dashboard.
4. Set From and To both to 2026-05-31.
5. Set From 2026-05-31 and To 2026-05-01 (reversed).
6. Untick the filter.

**Expected**
- Step 1: "All transactions (5)".
- Step 2: the defaults are From 2026-05-01, To 2026-05-15. After setting the range, the heading reads "Transactions, 2026-05-01 to 2026-05-31 (3 of 5)" and the rows are exactly May 1, May 15 and May 31.
- Step 3: the filter is still on with the same dates. Balance (all time) is **$400.00** (not filtered). "Selected period": Income $500.00, Expenses $50.00, Net $450.00. Spending by category shows housing $30.00 and food $20.00, and the highest is housing. Trends show only 2026-05.
- Step 4: on Transactions, 1 row (May 31).
- Step 5: the sidebar error "'From' must be on or before 'To'. Showing all dates." appears, and all 5 transactions are shown.
- Step 6: "All transactions (5)".

---

### ST-07 · Create, replace and remove a budget
**Covers:** F5, F9 · **Setup:** empty data folder.

**Steps**
1. Open Budgets.
2. Set food = 450.
3. Set housing = 1200.
4. Set food = 500.50.
5. Remove housing.
6. Restart and open Budgets.

**Expected**
- Step 1: "No budgets yet."
- Step 2: "Added budget: food, $450.00 per month".
- Step 4: the category picker shows "food (now $450.00)" before saving. After saving: "Updated budget: food, $500.50 per month". The table shows food $500.50 and housing $1,200.00, alphabetical.
- Step 5: "Removed budget: housing".
- Step 6: the table has exactly one row, food $500.50. `budgets.json` holds one entry, `monthly_limit` "500.50".

---

### ST-08 · Spending crosses 80% and 100% of a budget
**Covers:** F10 · **Setup:** food budget $100.00. Also income 3000.00 salary 2026-05-01, and expense 500.00 food 2026-04-30 (the previous month).

**Steps:** on Transactions, add these food expenses dated 2026-05-10 one at a time. After each, read the food row of "Budget status (May 2026)" on the Dashboard.

| After adding | Spent | Remaining | Status |
|---|---|---|---|
| 79.99 | $79.99 | $20.01 | On Track |
| 0.01 | $80.00 | $20.00 | Warning |
| 20.00 | $100.00 | $0.00 | Warning |
| 0.01 | $100.01 | -$0.01 | Over |

**Expected:** each row exactly as in the table. The April expense and the income never count toward May.

---

### ST-09 · An edit moves spending to another month, and both statuses change
**Covers:** F10, F12, F13 · **Setup:** food budget $100.00. Expenses: food 60.00 "Base April" 2026-04-05; food 30.00 "Dinner" 2026-05-10; food 55.00 "Base May" 2026-05-02.

**Steps**
1. On the Dashboard, set the date range 2026-04-01 to 2026-05-31. Read the budget status table.
2. On Transactions, change Dinner's date to 2026-04-25 and save.
3. Back on the Dashboard (range still on), read the budget status table.
4. Untick the filter and read the table for May.

**Expected**
- Step 1: the heading says "whole months". Rows: 2026-04 food $60.00 On Track; 2026-05 food $85.00 Warning.
- Step 3: 2026-04 food $90.00 Warning; 2026-05 food $55.00 On Track.
- Step 4: "Budget status (May 2026)": food $55.00 On Track.

---

### ST-10 · A monthly rule from Jan 31 across a leap February
**Covers:** F11 · **Setup:** empty data folder. **Today is 2028-01-31.**

**Steps**
1. On Recurring, create: expense, 1200.00, housing, Rent, Monthly, start 2028-01-31, no end date.
2. Set today to 2028-02-29 and open any page. Then repeat for 2028-03-30, 2028-03-31 and 2028-04-30.
3. Read the transactions and the Recurring list.

**Expected**
- Step 1: created without a confirmation step (the start is today). "Created: Rent, monthly on day 31. Added 1 transaction."
- Step 2: on 03-30 nothing new is added.
- Step 3: the transactions are exactly 2028-01-31, 2028-02-29, 2028-03-31 and 2028-04-30 (back to the 31st after February), each -$1,200.00 housing Rent. The Recurring list shows Schedule "Monthly on day 31", Next 2028-05-31, Status Active.

---

### ST-11 · A weekly rule catches up after a long gap
**Covers:** F11 · **Setup:** empty data folder.

**Steps**
1. On Recurring, create: expense, 15.00, food, Lunch, Weekly, start 2026-05-15 (today).
2. Set today to 2026-07-24 (10 weeks later) and open the Dashboard.
3. Open the Dashboard again.

**Expected**
- Step 1: 1 transaction (2026-05-15).
- Step 2: the notice "Added 10 recurring transactions due by today." appears. There are 11 transactions in total, every Friday from 2026-05-15 to 2026-07-24, with no date repeated.
- Step 3: no notice, still 11.

---

### ST-12 · Restart repeatedly; no duplicates
**Covers:** F5, F11 · **Setup:** empty data folder.

**Steps**
1. On Recurring, create: expense, 1200.00, housing, Rent, Monthly, start 2026-03-01. Note the confirmation step, then restart **without** confirming.
2. Create the same rule again and confirm.
3. Restart and open each page in turn (Dashboard, Transactions, Budgets, Recurring), five times over.

**Expected**
- Step 1: the warning reads "The start date is in the past. Creating this will add 3 transactions now, dated 2026-03-01 to 2026-05-01." After the restart there are no rules and no transactions: an unconfirmed rule is never saved.
- Step 2: "Created: Rent, monthly on day 1. Added 3 transactions."
- Step 3: no "Added …" notice ever appears. There are exactly 3 transactions (03-01, 04-01, 05-01) and 1 rule, and both files are byte-for-byte unchanged by the restarts.

---

### ST-13 · Delete a generated transaction; it does not come back
**Covers:** F4, F11 · **Setup:** the confirmed rule from ST-12, step 2 (transactions on 03-01, 04-01, 05-01).

**Steps**
1. On Transactions, delete the 2026-04-01 Rent (with confirmation).
2. Restart three times.
3. Set today to 2026-06-01 and open any page.

**Expected**
- Step 2: the transactions are 03-01 and 05-01 only.
- Step 3: 06-01 is added, and 04-01 is still absent. The transactions are 03-01, 05-01 and 06-01.

---

### ST-14 · Cancel a rule; nothing new is added, history is kept
**Covers:** F11 · **Setup:** a confirmed monthly rule: expense 1200.00 housing Rent, start 2026-04-01 (transactions 04-01, 05-01).

**Steps**
1. On Recurring, click "Cancel recurring transaction" without ticking the box.
2. Tick "I understand this cannot be undone" and click it again.
3. Set today to 2026-09-01 and open any page.

**Expected**
- Step 1: the warning "Tick the confirmation box to cancel." appears, and the rule is still active.
- Step 2: "Cancelled: Rent. Existing transactions were kept." The list shows Status "Cancelled 2026-05-15" and Next "—". The cancel section is gone, since no active rules are left.
- Step 3: still exactly 2 transactions (04-01, 05-01).

---

### ST-15 · A recurring expense pushes a budget to Over
**Covers:** F10, F11 · **Setup:** food budget $100.00. **Today is 2026-05-01.**

**Steps**
1. On Recurring, create: expense, 30.00, food, "Meal kit", Weekly, start 2026-05-01.
2. For each date below, set today and read the food row of the Dashboard's budget status.

**Expected**

| Today | Budget month | Spent | Status |
|---|---|---|---|
| 2026-05-01 | May 2026 | $30.00 | On Track |
| 2026-05-08 | May 2026 | $60.00 | On Track |
| 2026-05-15 | May 2026 | $90.00 | Warning |
| 2026-05-22 | May 2026 | $120.00 | Over |
| 2026-06-05 | June 2026 | $30.00 | On Track |

---

### ST-16 · An unreadable data file: a clear error, and the file is left unchanged
**Covers:** F5, F14 · **Setup:** for each combination below, an otherwise empty data folder holding only the bad file.

| File | Bad content |
|---|---|
| `transactions.json` | `{not json` |
| `transactions.json` | `{"schema_version": 99, "transactions": []}` |
| `budgets.json` | a budget with `monthly_limit` "-1" |
| `recurring_rules.json` | a rule with an invalid id |

**Steps:** open each of the four pages (Dashboard, Transactions, Budgets, Recurring).

**Expected:** every page shows an error starting with "Your data could not be loaded, so the app has stopped to avoid overwriting it." and nothing else on the page runs. Afterwards the bad file is byte-for-byte unchanged, and no other data file has been created.

---

## 8. Manual checks

Run against the real server (`streamlit run streamlit_app.py`) with a fresh `data/` folder, after the automated cases pass.

| ID | Check | Expected |
|---|---|---|
| M-01 | Charts, using the ST-01 data | The category bar chart shows housing and food with heights matching the table. The trends line chart shows two months with income and expense lines matching the table. |
| M-02 | Form clearing | After a successful add, the Add transaction form and the Set budget form are empty again. After an error, the typed values stay so they can be fixed. |
| M-03 | Layout | At a full-width window and a narrow (~800 px) one, every page is readable, with no overlapping widgets. The date filter is in the sidebar on every page. |
| M-04 | Real stop and restart | Add a transaction, a budget and a rule starting today. Stop the server (Ctrl+C), start it again, and everything is still there. No "Added …" notice appears after the restart, and no duplicate appears. |
| M-05 | Local only | `lsof -nP -iTCP:8501 -sTCP:LISTEN` shows only `127.0.0.1`. Opening the computer's LAN address on port 8501 from another device fails. |
| M-06 | No usage statistics | `streamlit config show` reports `gatherUsageStats = false` when run from the project root. |
| M-07 | Fresh clone | Following the README in a new folder and a new virtual environment, `make check` passes and the app opens at http://localhost:8501. |
| M-08 | Data kept out of git | After M-04, `git status` lists no file under `data/`. |

## 9. Regression

On the commit being released:

- `make check` runs every unit, integration, property and UI test, and fails below 85% line coverage of `src/`.
- **The v0 suite:** the report lists every v0 test with its outcome (kept and passing, deliberately changed, or removed, with the reason). The one deliberate change is the schema version check (V1-3, PR #6).

## 10. Execution

1. Confirm the entry criteria and record the commit hash.
2. Write `tests/system/test_v1_system.py` from §7, one function per case. These scripts are reviewed against this plan in their own pull request.
3. Run `pytest tests/system -v` and save the output.
4. Run M-01 to M-08 and record each result, with a screenshot for M-01 and M-03.
5. Run `make check`.
6. Write `docs/v1-system-test-report.md`: results per case, defects, the v0 regression list, and the requirement-to-test table.
7. If every exit criterion holds, tag `v1.0.0`.
