"""Budgets page: set, replace, and remove monthly category budgets (F9), with recommendations (F18)."""

from __future__ import annotations

import calendar
from typing import Dict

import streamlit as st

from src.application.budget_recommender import BudgetRecommendation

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
else:
    st.dataframe(
        [{"Category": b.category, "Monthly limit": money(b.monthly_limit)} for b in budgets],
        hide_index=True,
    )

    # --- Remove --------------------------------------------------------------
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

# --- Recommendations (F18) ---------------------------------------------------
st.subheader("Recommended budgets")
recs = svc.recommender.recommend(svc.clock.today())
month_names = [f"{calendar.month_abbr[m]} {y}" for y, m in recs.months]
if not recs.enough_history:
    first_year, first_month = recs.months[0]
    st.info(f"Recommendations need your spending from {calendar.month_name[first_month]} 1, {first_year} onwards "
            f"(the last {len(recs.months)} complete months).")
elif not recs.items:
    st.info(f"No category had spending in at least 2 of {', '.join(month_names)}.")
else:
    st.caption(f"The median of your monthly spending in {', '.join(month_names)}, rounded up to the next $10.")
    st.dataframe(
        [{"Category": r.category, "Recommended": money(r.amount),
          "Current limit": money(r.current_limit) if r.current_limit is not None else "—",
          **{name: money(total) for name, total in zip(month_names, r.monthly_totals)}}
         for r in recs.items],
        hide_index=True,
    )
    by_rec: Dict[str, BudgetRecommendation] = {r.category: r for r in recs.items}

    def use_recommendation() -> None:
        chosen = by_rec[st.session_state["rec_choice"]]
        st.session_state["budget_category"] = chosen.category
        st.session_state["budget_limit"] = str(chosen.amount)

    col_choice, col_use = st.columns([3, 1], vertical_alignment="bottom")
    col_choice.selectbox("Recommendation", list(by_rec), key="rec_choice")
    col_use.button("Use in the form", key="use_rec", on_click=use_recommendation,
                   help="Fills the Set a budget form at the top of the page; press Save budget to keep it.")
