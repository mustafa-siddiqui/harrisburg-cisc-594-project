"""Streamlit helpers shared by the pages."""

from __future__ import annotations

import streamlit as st

from src.domain.exceptions import PersistenceError, UnsupportedSchemaVersion
from src.ui import services
from src.ui.formatting import error_message

FLASH_KEY = "_flash"


def load_services() -> services.Services:
    """Build services and create due recurring transactions.

    If data can't be read, show the error and stop the page.

    Stopping here means nothing on the page can write to a file that failed
    to load (v1 plan §5).
    """
    try:
        svc = services.build_services()
    except (PersistenceError, UnsupportedSchemaVersion) as exc:
        st.error(
            "Your data could not be loaded, so the app has stopped to avoid "
            f"overwriting it. Details: {error_message(exc)}"
        )
        st.stop()
        raise  # unreachable: st.stop() ends the script run

    # Recurring transactions due through today are created on every rerun,
    # so an app left open past midnight still catches up (v1 plan §5).
    try:
        created = svc.recurring.generate_due()
    except PersistenceError as exc:
        st.error(
            "Recurring transactions could not be saved. Nothing was lost; "
            f"they will be added the next time the app opens. Details: {error_message(exc)}"
        )
        st.stop()
        raise  # unreachable
    if created:
        noun = "transaction" if len(created) == 1 else "transactions"
        st.toast(f"Added {len(created)} recurring {noun} due by today.")
    return svc


def flash(message: str) -> None:
    """Show a success message on the next rerun."""
    st.session_state[FLASH_KEY] = message


def reset_form(*keys: str) -> None:
    """Return a form's widgets to their defaults on the next rerun.

    Call after a successful save, before ``st.rerun()``. Forms don't use
    ``clear_on_submit``, because that also clears them after a validation
    error and the user would have to retype everything (DEF-2).
    """
    for key in keys:
        st.session_state.pop(key, None)


def show_flash() -> None:
    message = st.session_state.pop(FLASH_KEY, None)
    if message:
        st.success(message)
