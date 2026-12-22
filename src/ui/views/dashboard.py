"""Dashboard page: balance, this month, spending by category, monthly trends."""

from __future__ import annotations

import streamlit as st

from src.application.balance_calculator import BalanceCalculator
from src.domain.transaction import TransactionType
from src.ui.common import load_services
from src.ui.formatting import money

svc = load_services()
today = svc.clock.today()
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

st.subheader("Spending by category (all time)")
totals = svc.analyzer.category_totals(TransactionType.EXPENSE)
if totals:
    highest = svc.analyzer.highest_spending_category()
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

st.subheader("Monthly trends")
trends = svc.analyzer.monthly_trends()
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
