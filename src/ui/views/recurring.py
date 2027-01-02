"""Recurring page: create, review, and cancel recurring transactions (F11).

Due transactions are created by load_services() on every page, not here.
"""

from __future__ import annotations

import datetime

import streamlit as st

from src.domain.categories import ALLOWED_CATEGORIES
from src.domain.exceptions import FinanceTrackerError
from src.domain.recurring_rule import RecurringRule, describe_schedule, next_occurrence
from src.ui.common import flash, form_defaults, load_services, reset_form, show_flash
from src.ui.filters import EARLIEST_DATE, LATEST_DATE
from src.ui.formatting import error_message, money, signed_amount

PENDING_KEY = "_pending_rule"

svc = load_services()
today = svc.clock.today()

st.title("Recurring transactions")
st.caption(
    "A recurring transaction repeats on the start date's day of the month (the last day in "
    "shorter months) or on its weekday. Transactions are added automatically when they fall due."
)
show_flash()


def plural(n: int) -> str:
    return f"{n} transaction" if n == 1 else f"{n} transactions"


def create_rule(rule: RecurringRule) -> None:
    try:
        created = svc.recurring.create(rule)
    except FinanceTrackerError as exc:
        st.error(error_message(exc))
        return
    st.session_state.pop(PENDING_KEY, None)
    schedule = describe_schedule(rule)  # "Weekly on Friday" -> "weekly on Friday" mid-sentence
    flash(f"Created: {rule.description}, {schedule[0].lower()}{schedule[1:]}. Added {plural(len(created))}.")
    reset_form("new_rule")
    st.rerun()


# --- Create ------------------------------------------------------------------
st.subheader("New recurring transaction")
form_defaults("new_rule", {
    "rule_type": "expense",
    "rule_amount": "",
    "rule_category": ALLOWED_CATEGORIES[0],
    "rule_description": "",
    "rule_frequency": "monthly",
    "rule_start": today,
    "rule_end": None,
})
with st.form("new_rule"):
    col_type, col_amount, col_category = st.columns(3)
    rule_type = col_type.selectbox("Type", ["expense", "income"], format_func=str.capitalize, key="rule_type")
    rule_amount = col_amount.text_input("Amount ($)", placeholder="1200.00", key="rule_amount")
    rule_category = col_category.selectbox("Category", ALLOWED_CATEGORIES, key="rule_category")
    rule_description = st.text_input("Description", placeholder="Rent", key="rule_description")
    col_freq, col_start, col_end = st.columns(3)
    rule_frequency = col_freq.selectbox("Repeats", ["monthly", "weekly"], format_func=str.capitalize, key="rule_frequency")
    rule_start = col_start.date_input(
        "Start date", min_value=EARLIEST_DATE, max_value=LATEST_DATE, key="rule_start"
    )
    rule_end = col_end.date_input(
        "End date (optional)", min_value=EARLIEST_DATE, max_value=LATEST_DATE, key="rule_end"
    )
    submitted = st.form_submit_button("Create")

if submitted:
    st.session_state.pop(PENDING_KEY, None)
    try:
        draft = svc.recurring.draft(
            type=rule_type,
            amount=rule_amount,
            category=rule_category,
            description=rule_description,
            frequency=rule_frequency,
            start_date=rule_start.isoformat(),
            end_date=rule_end.isoformat() if rule_end else None,
        )
    except FinanceTrackerError as exc:
        st.error(error_message(exc))
    else:
        if draft.start_date < today and svc.recurring.preview(draft) > 0:
            st.session_state[PENDING_KEY] = draft  # ask first
        else:
            create_rule(draft)

pending = st.session_state.get(PENDING_KEY)
if pending is not None:
    dates = svc.recurring.due_dates(pending)
    st.warning(
        f"The start date is in the past. Creating this will add {plural(len(dates))} now, "
        f"dated {dates[0].isoformat()} to {dates[-1].isoformat()}."
    )
    col_yes, col_no = st.columns(2)
    if col_yes.button(f"Create and add {plural(len(dates))}", type="primary", key="confirm_rule"):
        create_rule(pending)
    if col_no.button("Don't create", key="discard_rule"):
        st.session_state.pop(PENDING_KEY, None)
        st.rerun()

# --- List --------------------------------------------------------------------
rules = svc.recurring.list_rules()
st.subheader(f"Your recurring transactions ({len(rules)})")
if not rules:
    st.info("No recurring transactions yet.")
    st.stop()


def status(rule: RecurringRule) -> str:
    if rule.is_cancelled:
        return f"Cancelled {rule.cancelled_on.isoformat()}"
    if next_occurrence(rule, max(today, rule.last_generated_date or datetime.date.min)) is None:
        return "Ended"
    return "Active"


def next_date(rule: RecurringRule) -> str:
    if rule.is_cancelled:
        return "—"
    upcoming = next_occurrence(rule, max(today, rule.last_generated_date or datetime.date.min))
    return "—" if upcoming is None else upcoming.isoformat()


st.dataframe(
    [
        {
            "Description": r.description,
            "Amount": money(signed_amount(r)),
            "Category": r.category,
            "Schedule": describe_schedule(r),
            "Starts": r.start_date.isoformat(),
            "Ends": r.end_date.isoformat() if r.end_date else "—",
            "Next": next_date(r),
            "Status": status(r),
        }
        for r in rules
    ],
    hide_index=True,
)

# --- Cancel ------------------------------------------------------------------
active = {str(r.id): r for r in rules if not r.is_cancelled}
if active:
    st.subheader("Cancel a recurring transaction")
    st.caption("Cancelling is permanent. Transactions already added are kept.")
    choice = st.selectbox(
        "Recurring transaction",
        list(active),
        format_func=lambda rid: f"{active[rid].description} · {describe_schedule(active[rid])} · {money(signed_amount(active[rid]))}",
        key="cancel_choice",
    )
    confirmed = st.checkbox("I understand this cannot be undone", key="cancel_confirm")
    if st.button("Cancel recurring transaction", key="cancel_button"):
        if not confirmed:
            st.warning("Tick the confirmation box to cancel.")
        else:
            try:
                svc.recurring.cancel(active[choice].id)
            except FinanceTrackerError as exc:
                st.error(error_message(exc))
            else:
                flash(f"Cancelled: {active[choice].description}. Existing transactions were kept.")
                st.rerun()
