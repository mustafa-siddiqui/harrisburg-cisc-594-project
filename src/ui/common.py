"""Streamlit helpers shared by the pages."""

from __future__ import annotations

import streamlit as st

from src.domain.exceptions import PersistenceError, UnsupportedSchemaVersion
from src.ui import services
from src.ui.formatting import error_message

FLASH_KEY = "_flash"


def load_services() -> services.Services:
    """Build services, or show the error and stop the page if data can't be read.

    Stopping here means nothing on the page can write to a file that failed
    to load (v1 plan §5).
    """
    try:
        return services.build_services()
    except (PersistenceError, UnsupportedSchemaVersion) as exc:
        st.error(
            "Your data could not be loaded, so the app has stopped to avoid "
            f"overwriting it. Details: {error_message(exc)}"
        )
        st.stop()
        raise  # unreachable: st.stop() ends the script run


def flash(message: str) -> None:
    """Show a success message on the next rerun."""
    st.session_state[FLASH_KEY] = message


def show_flash() -> None:
    message = st.session_state.pop(FLASH_KEY, None)
    if message:
        st.success(message)
