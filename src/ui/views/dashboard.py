"""Dashboard page: balance, this month, budget status, month-end forecast, spending by category, trends.

The sidebar date filter (F13) applies to everything except the all-time
balance, the "This month" figures and the forecast (F15), which is always
for the current month.
"""

from __future__ import annotations

import calendar

import streamlit as st

from src.application.balance_calculator import BalanceCalculator
from src.application.forecast_service import MIN_HISTORY_MONTHS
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

# --- Month-end forecast (F15) -----------------------------------------------
st.subheader(f"Month-end forecast ({today:%B %Y})")
forecast = svc.forecast.forecast(today)
if not forecast.enough_data:
    st.caption(f"Not enough data for a forecast yet: it needs {MIN_HISTORY_MONTHS} complete earlier months "
               "of transactions.")
elif not forecast.items:
    st.caption("No spending or budgets to forecast.")
else:
    for f in forecast.items:
        if f.projected_over and f.projected is not None and f.limit is not None:
            st.warning(f"{f.category} is on course to go over its budget: "
                       f"{money(f.projected)} forecast against a {money(f.limit)} limit.")
    basis = ", ".join(f"{calendar.month_abbr[m]} {y}" for y, m in forecast.history_months)
    st.caption(f"Spending so far this month, plus what you usually spent in the rest of the month in {basis}.")
    st.dataframe(
        [{"Category": f.category, "Spent so far": money(f.spent), "Forecast": "—" if f.projected is None else money(f.projected),
          "Limit": "—" if f.limit is None else money(f.limit)}
         for f in forecast.items],
        hide_index=True,
    )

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
