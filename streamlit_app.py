"""Personal Finance Tracker — Streamlit entry point.

Run from the project root:

    streamlit run streamlit_app.py

This file must stay in the project root: Streamlit adds the script's own
folder to the import path, and the pages import the `src` package.
"""

import streamlit as st

from src.ui import services
from src.ui.demo import render_demo_loader
from src.ui.filters import render_date_filter

st.set_page_config(page_title="Personal Finance Tracker", page_icon="💰", layout="wide")

PAGES = [
    st.Page("src/ui/views/dashboard.py", title="Dashboard", icon="📊", default=True),
    st.Page("src/ui/views/transactions.py", title="Transactions", icon="🧾"),
    st.Page("src/ui/views/budgets.py", title="Budgets", icon="🎯"),
    st.Page("src/ui/views/recurring.py", title="Recurring", icon="🔁"),
]

navigation = st.navigation(PAGES)
today = services.get_clock().today()
render_date_filter(today)
render_demo_loader(today)
navigation.run()
