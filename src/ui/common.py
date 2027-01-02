"""Streamlit helpers shared by the pages."""

from __future__ import annotations

from typing import Mapping

import streamlit as st

from src.domain.exceptions import PersistenceError, UnsupportedSchemaVersion
from src.ui import services
from src.ui.formatting import error_message

FLASH_KEY = "_flash"


def load_services() -> services.Services:
    """Build services and create due recurring transactions.

    If data can't be read, show the error and stop the page.

    Stopping here means nothing on the page can write to a file that failed
    to load.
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
    # so an app left open past midnight still catches up.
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


def form_defaults(form: str, defaults: Mapping[str, object]) -> None:
    """Give a form's widgets their starting values; call just before drawing the form.

    Values go through session state, which the browser always shows, when the
    form first appears and after ``reset_form(form)``. Otherwise the widgets
    keep what the user entered, so a validation error doesn't wipe the form.
    (``clear_on_submit`` would clear it after errors too, and removing a
    widget's session state doesn't clear what the browser displays.)
    """
    reset = st.session_state.pop(f"_reset_{form}", False)
    for key, value in defaults.items():
        if reset or key not in st.session_state:
            st.session_state[key] = value


def reset_form(form: str) -> None:
    """Return the form to its defaults on the next rerun; call after a successful save."""
    st.session_state[f"_reset_{form}"] = True


def show_flash() -> None:
    message = st.session_state.pop(FLASH_KEY, None)
    if message:
        st.success(message)
