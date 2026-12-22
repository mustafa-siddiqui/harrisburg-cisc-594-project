# Implementation Plan — Personal Finance Tracker (CISC 594)

Status: **v0.4** · Last updated: 2026-12-21 · Author: Mustafa Siddiqui

This plan turns the approved project proposal into ordered, testable work items. It covers repository setup, v1 (Budgeting & Automation), v2 (Smart Insights), the change control process, testing strategy, and the risk register seed.

Anything marked **[OPEN Qn]** is blocked on a decision listed in [Section 2](#2-open-questions). Each open question carries a recommended default so work can proceed if the decision is deferred.

---

## 1. Decisions Log

| # | Decision | Date | Source |
|---|----------|------|--------|
| D1 | Individual project; no paid APIs or LLMs; all "smart" logic runs locally | 2026-11-19 | Proposal discussion |
| D2 | v0 = CISC 593 backend, imported as **one fresh-copy commit**, tagged `v0.0.0`, credited in README | 2026-11-20 | User |
| D3 | UI = **Streamlit**, calling the application layer directly | 2026-11-19 | Proposal |
| D4 | v0 Flask JSON API is **retired** in v1 (removed with its tests; replaced by Streamlit `AppTest` system tests) | 2026-11-20 | User |
| D5 | Transaction editing **overwrites in place** (no edit history), using the same validation as `record()` | 2026-11-20 | User |
| D6 | Timeline is planned in **relative weeks**; real dates added later | 2026-11-20 | User |
| D7 | Storage stays **JSON** (no SQLite migration) | 2026-11-19 | Proposal |
| D8 | Category classifier, if built: scikit-learn TF-IDF + Multinomial Naive Bayes, trained only on the user's own history | 2026-11-19 | Proposal |
| D9 | **Category suggestions (F17) are the stretch goal** and the first item cut. Budget recommendations (F18) are core v2. Corrected 2026-12-14 to match the submitted proposal | 2026-11-19 | Proposal (final PDF) |
| D10 | Timeline is for internal reference only; no term length or checkpoints to plan around (was Q1) | 2026-11-20 | User |
| D11 | One **standing** monthly limit per category, applying to every month; changing it affects all months (was Q2) | 2026-11-20 | User |
| D12 | Budget status bands: *On Track* < 80%, *Warning* 80–100% inclusive, *Over* > 100%. Exactly 100% is valid (not Over) but warns (was Q3, Q3a) | 2026-11-20 | User |
| D13 | Recurring frequencies: **monthly and weekly** (was Q4) | 2026-11-20 | User |
| D14 | Recurring rules **catch up on every missed occurrence** up to today, unless the user has **cancelled** the rule. Cancelling stops future generation and keeps transactions already generated (was Q5) | 2026-11-20 | User |
| D15 | Recurring rules support an optional **end date** (inclusive) and **cancel**. A cancelled rule cannot be resumed; the user creates a new rule instead (was Q4a) | 2026-11-20 | User |
| D16 | Categories stay as v0's fixed list of 10 (was Q6) | 2026-12-14 | User |
| D17 | Recurring rules cannot be edited; cancel and create a new one | 2026-12-14 | User |
| D18 | A rule with a past start date creates all missed occurrences, after showing how many | 2026-12-14 | User |
| D19 | **No CI.** Tests run locally and are checked by us before merging | 2026-12-14 | User |
| D20 | README names the CISC 593 team (was Q11) | 2026-11-20 | User (reviewed README) |
| D21 | New and edited amounts allow at most 2 decimal places; existing files still load (v1 plan P1) | 2026-12-21 | User |
| D22 | `make check` runs all tests and fails below 85% line coverage of `src/` (test files excluded); Hypothesis for recurring dates and budget status (v1 plan P2) | 2026-12-21 | User |
| D23 | Budget status over a date range shows each calendar month the range touches, evaluated as a whole month (v1 plan P3) | 2026-12-21 | User |
| D24 | Future-dated transactions stay allowed and count toward the balance and their own month's budget (v1 plan P4) | 2026-12-21 | User |

---

## 2. Open Questions

Please answer inline (or tell me) and I will move each into the Decisions Log.

| # | Question | Recommended default | Blocks |
|---|----------|---------------------|--------|
| Q7 | Should the UI include a "Load demo data" action (synthetic history) so the instructor can see v2 features without months of entries? | Yes, behind a clearly labeled sidebar button that never overwrites real data without confirmation | v2 demo |
| Q9 | Does the course provide a template for system test plans/reports or a risk register? | Reuse the CISC 593 `system-test-plan.md` structure | §6, §7 |

---

## 3. Requirement IDs

v0 IDs are kept so traceability carries over. New IDs continue the sequence.

| ID | Requirement | Version |
|----|-------------|---------|
| F1–F6, F8 | Record, view, balance, delete, persist, validate, analyze (inherited) | v0 |
| F7 | Flask JSON UI (inherited) | v0, **retired in v1** |
| F9 | Create, update, and delete monthly category budgets | v1 |
| F10 | Evaluate budget status (On Track / Warning / Over) for a given month | v1 |
| F11 | Recurring transaction rules with automatic, duplicate-free generation | v1 |
| F12 | Edit an existing transaction | v1 |
| F13 | Date-range filtering for listing and all analytics | v1 |
| F14 | Streamlit user interface (dashboard, transactions, budgets, recurring) | v1 |
| F15 | Month-end spending forecast per category with early budget warnings | v2 |
| F16 | Unusual-transaction (anomaly) detection | v2 |
| F17 | Category suggestion learned from the user's history (stretch) | v2 |
| F18 | Budget recommendations | v2 |
| T1 | Seeded synthetic data generator with ground-truth manifest (test tooling) | v2 (start late v1) |

---

## 4. Target Architecture

The v0 layering stays. New modules slot into the existing layers; nothing in the domain layer does I/O.

```
UI (Streamlit)            streamlit_app.py, src/ui/views/*.py               [F14]
  └─ composition root     src/ui/services.py  (rebuilds repos + services each rerun)
Application               Ledger (+update)            [F1,F2,F4,F12]
                          BalanceCalculator           [F3]
                          Analyzer (+date range)      [F8,F13]
                          BudgetService               [F9,F10]
                          RecurringService            [F11]
                          ForecastService             [F15]   v2
                          AnomalyDetector             [F16]   v2
                          CategorySuggester           [F17]   v2 stretch
                          BudgetRecommender           [F18]   v2
Domain (pure)             Transaction (+source_rule_id), Budget, BudgetStatus,
                          RecurringRule, Frequency, Validator, exceptions,
                          Clock interface (SystemClock / FixedClock)
Repository                TransactionRepositoryInterface (+update)
                          BudgetRepositoryInterface      -> JsonBudgetRepository
                          RecurringRuleRepositoryInterface -> JsonRecurringRuleRepository
Tooling                   tools/generate_synthetic_data.py   [T1]
```

**Cross-cutting design choices:**

- **Clock abstraction (introduced in v1).** Recurring generation, budget "current month", and v2 forecasts all depend on *today*. Injecting a `Clock` (`SystemClock` in production, `FixedClock` in tests) makes every time-dependent behavior deterministic to test. This choice is the main enabler for v2's frozen-clock forecast tests.
- **One JSON file per entity type:** `data/transactions.json`, `data/budgets.json`, `data/recurring_rules.json`. Each has its own `schema_version`, following the v0 pattern.
- **Transaction schema v1 → v2.** Adds an optional `source_rule_id` (which recurring rule generated it, or `null`). The repository reads `schema_version: 1` files, treating the missing field as `null`, and writes version 2. This is a planned, tested migration (see risk R2).
- **Money stays `Decimal` end to end.** Floats appear only inside v2 statistics and ML. Results are converted back to `Decimal` and rounded to cents at the service boundary.

---

## 5. Phase 0 — Repository Setup and Baseline (Week 1)

| # | Task | Done when |
|---|------|-----------|
| 0.1 | ✅ `git init -b main` in the project folder | Done 2026-11-20 |
| 0.2 | You create the GitHub repo and add it as `origin` | `git remote -v` shows it |
| 0.3 | Copy the v0 files from the CISC 593 repo, **excluding** `.git/`, `.venv/`, `.pytest_cache/`, `__pycache__/`, `.DS_Store`, and `data/transactions.json` (keep `data/.gitkeep`) | Working tree matches v0 minus excluded files |
| 0.4 | Add an acknowledgement to the README: source course, original repo, teammates | README reviewed |
| 0.5 | Verify the baseline: create a venv, install requirements, `make test` → expect **149 passed** | Output recorded in the commit message |
| 0.6 | Single commit `Import v0 baseline from CISC 593`; tag `v0.0.0`; push `main` + tag | Tag visible on GitHub |
| 0.7 | Add this plan, `docs/risks.md`, `CHANGELOG.md`, and the development workflow section of the README (in its own commit after the tag) | Files on `main` |
| 0.8 | GitHub setup: Issue templates (feature, defect), PR template, labels (`feature`, `defect`, `test`, `docs`, `v1`, `v2`, `risk`), milestones `v1.0.0` and `v2.0.0` | Visible in repo settings |
| 0.9 | ~~GitHub Actions CI~~ Dropped (D19). `make check` runs locally instead | See v1 plan |
| 0.10 | Branch protection on `main`: require PR, no force pushes. Required approvals = 0 (solo project) | A direct push to `main` is rejected |
| 0.11 | Give the instructor read access to the repo | Instructor confirms |
| 0.12 | First cleanup PR (exercises the process): remove the dead duplicate `src/application/validator.py` and its test, and remove `main.py` (running it deletes `data/transactions.json`) | Tests pass, merged via PR |

Note: from task 0.7 onward, **every** change goes through the change control process (§6).

---

## 6. Change Control Process

Published as the "Development workflow" section of the README; detailed here.

1. **Request.** Every change starts as a GitHub Issue (feature, defect, test, or docs), labeled with its version and linked to a requirement ID (F*n*). Defects found during system testing are labeled `defect` and note `found-in: v1-system-test` (or `v2-…`).
2. **Branch.** `feature/<issue#>-<slug>` or `fix/<issue#>-<slug>`, cut from `main`.
3. **Implement and test.** Code and tests land in the same branch. Unit tests sit beside the module (v0 convention); system tests go in `tests/`.
4. **Pull request.** The template requires: linked issue, requirement IDs, summary of tests added, local `make check` result, and a risk impact note (does this touch an item in `docs/risks.md`?).
5. **Review.** Self-review against the PR checklist, and `make check` must pass locally.
6. **Merge.** Squash-merge to `main`. Delete the branch.
7. **Release.** Release only after the version's system test passes. Then: update `CHANGELOG.md`, commit the system test report, tag `vX.Y.Z`, and publish a GitHub Release.
8. **Freeze rule.** Once v1 system testing starts, only `defect` PRs merge into `main` until `v1.0.0` is tagged. v2 work waits for the tag.

---

## 7. Testing Strategy

| Level | Tooling | Scope |
|-------|---------|-------|
| Unit | pytest, pytest-mock, Hypothesis | Each domain/application/repository class in isolation; repositories and the clock are mocked or faked |
| Integration | pytest + temp dirs | Services + real JSON repositories on disk (extends v0's `tests/test_system_backend.py` pattern) |
| System (UI) | Streamlit `streamlit.testing.v1.AppTest` | End-to-end user workflows through the actual UI, against temp data files |
| Regression | Full suite, run locally | All prior-version tests rerun before every merge |
| v2 evaluation | pytest + T1 synthetic data | Accuracy / precision-recall thresholds against known ground truth |

**Per-version system test deliverables:** `docs/v1-system-test-plan.md` → execution → `docs/v1-system-test-report.md` (each case: ID, requirement, steps, expected, actual, pass/fail, defect link), and the same for v2. Each plan includes a requirement → test traceability matrix.

**Coverage:** `make check` enforces the threshold proposed in the v1 plan. Streamlit page files are covered by `AppTest` rather than line coverage.

---

## 8. Version Work Breakdown

Each work item ≈ one Issue and one PR, unless noted.

### 8.1 v1 — Budgeting and Automation

See the detailed [v1 implementation plan](v1-implementation-plan.md), which covers behavior, design, work packages V1-1 to V1-10, and system tests.

### 8.2 v2 — Smart Insights

#### V2-0 · Synthetic data generator (T1) — start in the last v1 week if time allows
- `tools/generate_synthetic_data.py --seed N --months M --out DIR`: a realistic profile (salary, rent, utilities, groceries with merchant-name variation, dining, transport, entertainment), **planted anomalies**, and a ground-truth manifest (`manifest.json`: which ids are anomalies, true categories).
- Same seed → identical output (tested).
- Description templates should vary (typos, store numbers, casing), so the classifier evaluation isn't trivially easy (see R7).

#### V2-1 · Spending forecast + early warnings (F15)
- For the current month and each category: `projected = spent_so_far + remaining_days × blended_daily_rate`, where the blend weights the current month's pace against the trailing 3-month average by the fraction of the month elapsed.
- If `projected > budget limit`, emit a warning (*Projected Over*).
- **Minimum data:** ≥ 2 prior months of history in that category, *or* ≥ 7 days elapsed this month; otherwise "not enough data".
- **Tests:** `FixedClock` at day 1 / mid-month / last day; hand-calculated expected values on small fixtures; cold start; **backtest** over held-out synthetic months with an accuracy tolerance (initially mean absolute percentage error ≤ 20% on stable categories). The tolerance is finalized after the first baseline run and recorded in the test plan.

#### V2-2 · Anomaly detection (F16)
- Per category, flag an expense if its amount is far from that category's typical amount, using robust statistics (median + MAD-based z-score, cutoff ≈ 3.5).
- Requires ≥ 5 prior transactions in the category.
- Returns the transaction, a score, and a plain-language reason ("4.8× your typical Food transaction").
- **Tests:** hand-built fixtures (clear outlier, no outlier, all identical amounts → MAD = 0 handled), insufficient history, and precision/recall against planted anomalies (target recall ≥ 0.9, precision ≥ 0.7; finalized in the test plan).

#### V2-3 · Category suggestions (F17, stretch)
- `CategorySuggester` interface; `NaiveBayesCategorySuggester` uses `TfidfVectorizer` (character n-grams, which suit merchant names) + `MultinomialNB`.
- Retrained on load and after each new or edited transaction (data is small, so this is cheap).
- **Gates:** ≥ 20 labeled transactions and ≥ 2 categories; show a suggestion only if confidence ≥ 0.6. The user always confirms.
- **Tests:** gates (below threshold → no suggestion), deterministic output for a fixed training set, held-out accuracy on synthetic data (target ≥ 80%), the UI pre-fill path via `AppTest`, and a stub suggester for UI tests.

#### V2-4 · Budget recommendations (F18)
- Recommend the median of the last 3 months' spend per category, rounded up to the nearest $10. The user can accept the suggestion into a v1 budget.
- **Tests:** fixtures and an insufficient-history case.

#### V2-5 · UI integration
- Dashboard gains a forecast column, *Projected Over* warnings, and an "Unusual transactions" panel. The add-transaction form pre-fills a suggested category with its confidence. Demo-data loader [OPEN Q7].

#### V2-6 · v2 system test and release
- Same process as V1-10, plus the evaluation suite results (accuracy / precision / recall tables) in the report. The full v0+v1 regression suite must pass. Tag `v2.0.0`.

---

## 9. Timeline (relative weeks, internal reference only — D10)

| Week | Work | Milestone |
|------|------|-----------|
| 1 | Rest of Phase 0 · V1-1, V1-2 | App runs in Streamlit |
| 2 | V1-3, V1-4, V1-5 | |
| 3 | V1-6, V1-7 | Budgets complete |
| 4 | V1-8, V1-9 | v1 feature-complete |
| 5 | V1-10 system test, defect fixes | **`v1.0.0` released** |
| 6 | V2-0 | Synthetic data ready |
| 7 | V2-1 | |
| 8 | V2-2 | |
| 9 | V2-4 | |
| 10 | V2-5 (+ V2-3 if on schedule) | v2 feature-complete |
| 11 | V2-6 system test, defect fixes | **`v2.0.0` released** |
| 12 | Buffer, final documentation, demo prep | Submission |

---

## 10. Risk Register Seed (to become `docs/risks.md`)

| ID | Risk | Version | Likelihood / Impact | Mitigation | Trigger to watch |
|----|------|---------|---------------------|------------|------------------|
| R1 | Recurring generation creates duplicate or missed transactions (restarts, month-end, leap years, deleted occurrences) | v1 | M / H | `last_generated_date` as source of truth; FixedClock tests; Hypothesis date properties | Any duplicate seen in exploratory testing |
| R2 | Transaction schema change (v1 → v2) corrupts or rejects existing data files | v1 | L / H | Versioned reader; fixture-based migration tests; never overwrite a file that failed to load | Load errors on old fixtures |
| R3 | Adding editing breaks v0's assumption that transactions are immutable (analytics, recurring links) | v1 | M / M | Full v0 regression suite on every PR; edit tests that re-check balances and analytics | Regression failures |
| R4 | Time-dependent logic gives flaky tests | v1, v2 | M / M | Clock abstraction; no `date.today()` outside `SystemClock` (enforced by a test) | Test passes or fails depending on the run date |
| R5 | Streamlit learning curve / rerun model causes UI bugs (state lost, double submits) | v1 | M / M | Keep the UI thin; `st.form` for submissions; `AppTest` for each workflow | UI work exceeding Week 4 |
| R6 | Sparse history makes forecasts and suggestions unreliable (cold start) | v2 | H / M | Minimum-data gates; "not enough data" states; tests for each gate | — |
| R7 | Evaluation on self-generated synthetic data overstates accuracy | v2 | M / M | Varied templates, noise, and typos; hold out a separately seeded dataset; report the limitation honestly | Accuracy near 100% on the first run |
| R8 | Non-exact outputs make pass/fail criteria hard to define | v2 | M / M | Tolerances and thresholds fixed in the test plan *before* execution | — |
| R9 | scikit-learn adds dependency/version issues | v2 | L / L | Pin versions in requirements | Install failures |
| R10 | Scope exceeds a one-person term | All | M / H | Must-have vs. stretch list; cut F17 first | A milestone missed by > 3 days |
| R11 | Without CI, a merge could skip the tests | All | M / M | `make check` result pasted in every PR; full run before each release | A PR without a recorded result |
| R12 | Financial data exposed on the network, or usage data sent by Streamlit | v1, v2 | L / H | Bind to localhost; turn usage statistics off; verify before release | Config missing or changed |

Each risk is reviewed at every version boundary (logged in the system test report).

---

## 11. Definition of Done

**Per work item:** code + unit tests merged via a PR, `make check` passing, coverage threshold met, docs updated if behavior changed.

**Per version:** all its F-requirements traced to passing system tests; full regression suite green; system test report committed; risks reviewed; CHANGELOG updated; tag + GitHub Release published; instructor can check out the tag and run it with the README instructions.
