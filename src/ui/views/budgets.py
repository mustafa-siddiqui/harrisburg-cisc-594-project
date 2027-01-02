"""Budgets page: set, replace, and remove monthly category budgets (F9)."""

from __future__ import annotations

import streamlit as st

from src.domain.categories import ALLOWED_CATEGORIES
from src.domain.exceptions import FinanceTrackerError
from src.ui.common import flash, form_defaults, load_services, reset_form, show_flash
from src.ui.formatting import error_message, money

svc = load_services()

st.title("Budgets")
st.caption("A budget is a spending limit for one category that applies to every month.")
show_flash()

budgets = svc.budgets.list_budgets()
by_category = {b.category: b for b in budgets}

# --- Set or replace ----------------------------------------------------------
st.subheader("Set a budget")
form_defaults("set_budget", {"budget_category": ALLOWED_CATEGORIES[0], "budget_limit": ""})
with st.form("set_budget"):
    col_category, col_limit = st.columns(2)
    category = col_category.selectbox(
        "Category",
        ALLOWED_CATEGORIES,
        format_func=lambda c: f"{c} (now {money(by_category[c].monthly_limit)})" if c in by_category else c,
        key="budget_category",
    )
    limit = col_limit.text_input("Monthly limit ($)", placeholder="450.00", key="budget_limit")
    submitted = st.form_submit_button("Save budget")

if submitted:
    replacing = category in by_category
    try:
        saved = svc.budgets.set_budget(category, limit)
    except FinanceTrackerError as exc:
        st.error(error_message(exc))
    else:
        verb = "Updated" if replacing else "Added"
        flash(f"{verb} budget: {saved.category}, {money(saved.monthly_limit)} per month")
        reset_form("set_budget")
        st.rerun()

# --- List --------------------------------------------------------------------
st.subheader(f"Your budgets ({len(budgets)})")
if not budgets:
    st.info("No budgets yet.")
    st.stop()

st.dataframe(
    [{"Category": b.category, "Monthly limit": money(b.monthly_limit)} for b in budgets],
    hide_index=True,
)

# --- Remove ------------------------------------------------------------------
st.subheader("Remove a budget")
to_remove = st.selectbox("Budget", [b.category for b in budgets], key="remove_choice")
if st.button("Remove budget", key="remove_button"):
    try:
        svc.budgets.remove_budget(to_remove)
    except FinanceTrackerError as exc:
        st.error(error_message(exc))
    else:
        flash(f"Removed budget: {to_remove}")
        st.rerun()
