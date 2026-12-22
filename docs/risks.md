# Risk Register

Reviewed at every version boundary; each review is logged at the bottom. Likelihood and impact: L = low, M = medium, H = high.

| ID | Risk | Version | L / I | Mitigation | Trigger to watch | Status |
|----|------|---------|-------|------------|------------------|--------|
| R1 | Recurring generation creates duplicate or missed transactions (restarts, month-end, leap years, deleted occurrences, a crash between file writes) | v1 | M / H | Deterministic ids for generated transactions; save transactions before advancing `last_generated_date`; fixed-clock tests; Hypothesis date properties | Any duplicate seen in testing | Open |
| R2 | Transaction schema change (1 → 2) corrupts or rejects existing data files | v1 | L / H | Versioned reader; a real v0 file as a test fixture; never write after a failed load | Load errors on old fixtures | Open |
| R3 | Adding editing breaks v0's assumption that transactions are immutable | v1 | M / M | Full v0 regression suite before every merge; edit tests that re-check balance and analytics | Regression failures | Open |
| R4 | Time-dependent logic gives flaky tests | v1, v2 | M / M | Injected `Clock`; a test forbids `date.today()` outside `SystemClock` | A test whose result depends on the run date | Open |
| R5 | Streamlit's rerun model causes UI bugs (stale state, repeated actions) | v1 | M / M | Thin UI; reload from disk on every rerun; `AppTest` per workflow | UI work running over schedule | Open |
| R6 | Sparse history makes forecasts and recommendations unreliable (cold start) | v2 | H / M | Minimum-data gates; "not enough data" states | — | Open |
| R7 | Evaluation on self-generated synthetic data overstates accuracy | v2 | M / M | Varied templates and noise; a separately seeded hold-out set; report the limitation | Near-perfect accuracy on the first run | Open |
| R8 | Non-exact outputs make pass/fail criteria hard to define | v2 | M / M | Tolerances fixed in the test plan before execution | — | Open |
| R9 | scikit-learn adds dependency or version issues | v2 | L / L | Pinned versions | Install failures | Open |
| R10 | Scope exceeds a one-person term | All | M / H | Must-have vs. stretch list; cut F17 (category suggestions) first | A milestone missed by more than 3 days | Open |
| R11 | Without CI, a merge could skip the tests | All | M / M | `make check` result recorded in every PR; full run before each release | A PR without a recorded result | Open |
| R12 | Financial data exposed on the network, or usage data sent by Streamlit | v1, v2 | L / H | Bind to localhost; usage statistics off; both checked before release | Config missing or changed | Open |

## Review log

| Date | Boundary | Changes |
|------|----------|---------|
| 2026-12-21 | Register created (start of v1) | Initial entries R1–R12 |
