"""Transactions page: add, list, edit, and delete transactions."""

from __future__ import annotations

import streamlit as st

from src.domain.categories import ALLOWED_CATEGORIES
from src.domain.exceptions import FinanceTrackerError
from src.ui.common import flash, form_defaults, load_services, reset_form, show_flash
from src.ui.filters import EARLIEST_DATE, LATEST_DATE, current_period, period_label
from src.ui.formatting import error_message, transaction_label, transaction_rows

svc = load_services()

st.title("Transactions")
show_flash()

# --- Add -------------------------------------------------------------------
st.subheader("Add a transaction")
form_defaults("add_transaction", {
    "add_type": "expense",
    "add_amount": "",
    "add_category": ALLOWED_CATEGORIES[0],
    "add_description": "",
    "add_date": svc.clock.today(),
})
with st.form("add_transaction"):
    col_type, col_amount, col_category = st.columns(3)
    txn_type = col_type.selectbox("Type", ["expense", "income"], format_func=str.capitalize, key="add_type")
    amount = col_amount.text_input("Amount ($)", placeholder="42.50", key="add_amount")
    category = col_category.selectbox("Category", ALLOWED_CATEGORIES, key="add_category")
    col_desc, col_date = st.columns([2, 1])
    description = col_desc.text_input("Description", key="add_description")
    day = col_date.date_input(
        "Date",
        min_value=EARLIEST_DATE,
        max_value=LATEST_DATE,
        key="add_date",
    )
    submitted = st.form_submit_button("Add transaction")

if submitted:
    try:
        txn = svc.ledger.record(
            type=txn_type,
            amount=amount,
            category=category,
            description=description,
            date=day.isoformat(),
        )
    except FinanceTrackerError as exc:
        st.error(error_message(exc))
    else:
        flash(f"Added: {transaction_label(txn)}")
        reset_form("add_transaction")
        st.rerun()

# --- List ------------------------------------------------------------------
period = current_period()
all_count = len(svc.ledger.list_all())
transactions = svc.ledger.list_all(period)
if period is None:
    st.subheader(f"All transactions ({all_count})")
else:
    st.subheader(f"Transactions, {period_label(period)} ({len(transactions)} of {all_count})")
if not transactions:
    st.info("No transactions yet." if all_count == 0 else "No transactions in the selected date range.")
    st.stop()

st.dataframe(transaction_rows(transactions), hide_index=True)

# --- Edit or delete --------------------------------------------------------
st.subheader("Edit or delete a transaction")
by_id = {str(t.id): t for t in sorted(transactions, key=lambda t: (t.date, str(t.id)), reverse=True)}
selected = st.selectbox(
    "Transaction",
    list(by_id),
    format_func=lambda txn_id: transaction_label(by_id[txn_id]),
    key="manage_choice",
)
chosen = by_id[selected]

# Widget keys include the id, so picking another transaction refills the form.
with st.form(f"edit_{selected}"):
    col_type, col_amount, col_category = st.columns(3)
    types = ["expense", "income"]
    new_type = col_type.selectbox(
        "Type", types, index=types.index(chosen.type.value), format_func=str.capitalize, key=f"edit_type_{selected}"
    )
    new_amount = col_amount.text_input("Amount ($)", value=str(chosen.amount), key=f"edit_amount_{selected}")
    new_category = col_category.selectbox(
        "Category",
        ALLOWED_CATEGORIES,
        index=ALLOWED_CATEGORIES.index(chosen.category) if chosen.category in ALLOWED_CATEGORIES else 0,
        key=f"edit_category_{selected}",
    )
    col_desc, col_date = st.columns([2, 1])
    new_description = col_desc.text_input("Description", value=chosen.description, key=f"edit_description_{selected}")
    new_day = col_date.date_input(
        "Date", value=chosen.date, min_value=EARLIEST_DATE, max_value=LATEST_DATE, key=f"edit_date_{selected}"
    )
    if chosen.source_rule_id is not None:
        st.caption("Created by a recurring rule. Editing it here does not change the rule.")
    save_edit = st.form_submit_button("Save changes")

if save_edit:
    try:
        edited = svc.ledger.update(
            chosen.id,
            type=new_type,
            amount=new_amount,
            category=new_category,
            description=new_description,
            date=new_day.isoformat(),
        )
    except FinanceTrackerError as exc:
        st.error(error_message(exc))
    else:
        flash(f"Saved: {transaction_label(edited)}")
        st.rerun()

confirmed = st.checkbox("I understand deleting cannot be undone", key="delete_confirm")
if st.button("Delete", type="primary", key="delete_button"):
    if not confirmed:
        st.warning("Tick the confirmation box to delete.")
    else:
        try:
            svc.ledger.delete(chosen.id)
        except FinanceTrackerError as exc:
            st.error(error_message(exc))
        else:
            flash(f"Deleted: {transaction_label(chosen)}")
            st.rerun()
