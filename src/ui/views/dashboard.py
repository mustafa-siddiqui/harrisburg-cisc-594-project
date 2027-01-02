"""Dashboard page: balance, this month, budget status, spending by category,
unusual transactions (F16), trends.

The sidebar date filter (F13) applies to everything except the all-time
balance and the "This month" figures.
"""

from __future__ import annotations

import streamlit as st

from src.application.anomaly_detector import MIN_EARLIER, MIN_RATIO
from src.application.balance_calculator import BalanceCalculator
from src.domain.transaction import TransactionType
from src.ui.common import load_services
from src.ui.filters import current_period, period_label
from src.ui.formatting import money

svc = load_services()
today = svc.clock.today()
period = current_period()
label = period_label(period)
transactions = svc.ledger.list_all()

st.title("Dashboard")

if not transactions:
    st.info("No transactions yet. Add one on the Transactions page.")
    st.stop()

balance = BalanceCalculator.calculate(transactions)
month = svc.analyzer.monthly_summary(today.year, today.month)

st.metric("Balance (all time)", money(balance))

st.subheader(f"This month ({today:%B %Y})")
col_in, col_out, col_net = st.columns(3)
col_in.metric("Income", money(month.total_income))
col_out.metric("Expenses", money(month.total_expenses))
col_net.metric("Net", money(month.net))

if period is not None:
    st.subheader(f"Selected period ({label})")
    chosen = svc.analyzer.totals(period)
    col_in, col_out, col_net = st.columns(3)
    col_in.metric("Income (selected period)", money(chosen.total_income))
    col_out.metric("Expenses (selected period)", money(chosen.total_expenses))
    col_net.metric("Net (selected period)", money(chosen.net))

# --- Budget status (F10) -----------------------------------------------------
if period is None:
    st.subheader(f"Budget status ({today:%B %Y})")
    reports = svc.budgets.statuses(today.year, today.month)
else:
    st.subheader(f"Budget status ({label}, whole months)")
    st.caption("Budgets are monthly, so each month the range touches is shown in full.")
    reports = svc.budgets.statuses_for(period)

if reports:
    rows = []
    for r in reports:
        row = {} if period is None else {"Month": f"{r.year}-{r.month:02d}"}
        row.update(
            {
                "Category": r.category,
                "Limit": "—" if r.limit is None else money(r.limit),
                "Spent": money(r.spent),
                "Remaining": "—" if r.remaining is None else money(r.remaining),
                "Status": r.status.value,
            }
        )
        rows.append(row)
    st.dataframe(rows, hide_index=True)
else:
    st.caption("No budgets set and no spending to show. Add a budget on the Budgets page.")

st.subheader(f"Spending by category ({label})")
totals = svc.analyzer.category_totals(TransactionType.EXPENSE, period)
if totals:
    highest = svc.analyzer.highest_spending_category(period)
    st.metric("Highest spending category", highest.category, money(highest.total), delta_color="off")
    ordered = sorted(totals.items(), key=lambda item: item[1], reverse=True)
    st.bar_chart(
        {"Category": [c for c, _ in ordered], "Spent": [float(t) for _, t in ordered]},
        x="Category",
        y="Spent",
    )
    st.dataframe(
        [{"Category": c, "Spent": money(t)} for c, t in ordered],
        hide_index=True,
    )
else:
    st.caption("No expenses recorded yet.")

# --- Unusual transactions (F16) ---------------------------------------------
st.subheader(f"Unusual transactions ({label})")
st.caption(f"Expenses at least {MIN_RATIO:g} times your typical amount in their category and far outside its "
           f"usual range. A category needs {MIN_EARLIER} earlier expenses before anything in it is checked.")
found = svc.anomalies.unusual(period)
if found:
    st.dataframe(
        [{"Date": u.transaction.date.isoformat(), "Category": u.transaction.category,
          "Description": u.transaction.description, "Amount": money(u.transaction.amount), "Why": u.reason}
         for u in found],
        hide_index=True,
    )
else:
    st.caption("Nothing unusual found.")

st.subheader(f"Monthly trends ({label})")
trends = svc.analyzer.monthly_trends(period)
if not trends:
    st.caption("No transactions in this period.")
    st.stop()
labels = [f"{s.year}-{s.month:02d}" for s in trends]
st.line_chart(
    {
        "Month": labels,
        "Income": [float(s.total_income) for s in trends],
        "Expenses": [float(s.total_expenses) for s in trends],
    },
    x="Month",
    y=["Income", "Expenses"],
)
st.dataframe(
    [
        {
            "Month": label,
            "Income": money(s.total_income),
            "Expenses": money(s.total_expenses),
            "Net": money(s.net),
        }
        for label, s in zip(labels, trends)
    ],
    hide_index=True,
)
