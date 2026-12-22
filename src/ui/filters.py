"""Sidebar date-range filter shared by every page (F13).

It is drawn by streamlit_app.py, which runs on every page, so its value
stays the same when the user switches pages.
"""

from __future__ import annotations

import datetime
from typing import Optional

import streamlit as st

from src.domain.date_range import DateRange
from src.domain.exceptions import ValidationError

PERIOD_KEY = "_period"
EARLIEST_DATE = datetime.date(1900, 1, 1)
LATEST_DATE = datetime.date(2100, 12, 31)


def render_date_filter(today: datetime.date) -> Optional[DateRange]:
    """Draw the filter and remember the chosen range (None = no filter)."""
    st.sidebar.header("Filter")
    enabled = st.sidebar.checkbox("Limit to a date range", key="filter_on")
    period: Optional[DateRange] = None
    if enabled:
        start = st.sidebar.date_input(
            "From", value=today.replace(day=1), min_value=EARLIEST_DATE, max_value=LATEST_DATE, key="filter_start"
        )
        end = st.sidebar.date_input(
            "To", value=today, min_value=EARLIEST_DATE, max_value=LATEST_DATE, key="filter_end"
        )
        try:
            period = DateRange(start, end)
        except ValidationError:
            st.sidebar.error("'From' must be on or before 'To'. Showing all dates.")
    st.session_state[PERIOD_KEY] = period
    return period


def current_period() -> Optional[DateRange]:
    """The range chosen in the sidebar on this run, or None."""
    return st.session_state.get(PERIOD_KEY)


def period_label(period: Optional[DateRange]) -> str:
    if period is None:
        return "all time"
    return f"{period.start.isoformat()} to {period.end.isoformat()}"
