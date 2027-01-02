"""Sidebar control that replaces the data with generated demo data.

The demo shows the v2 insights without months of real entries. Each load
uses a new random seed unless one is entered, and the seed is reported so
the same demo can be loaded again. Existing data is only replaced after the
user ticks a confirmation box, and is first copied to ``*.before-demo.json``
in the data folder.
"""

from __future__ import annotations

import datetime
import random
import shutil
from pathlib import Path
from typing import List, Optional

import streamlit as st

from src.application.demo_data import DemoData, generate
from src.repository.json_transaction_repository import JsonTransactionRepository
from src.ui import services
from src.ui.common import flash

DEMO_MONTHS = 6
MAX_SEED = 2**31 - 1
BACKUP_SUFFIX = ".before-demo.json"
WARNING_KEY = "_demo_warning"


def render_demo_loader(today: datetime.date) -> None:
    """Draw the Demo data section in the sidebar; the button loads demo data."""
    has_data = any(f.exists() for f in _data_files())
    with st.sidebar.expander("Demo data"):
        st.caption(f"{DEMO_MONTHS} months of made-up transactions, different each time, "
                   "to try the forecast, unusual transactions and budget recommendations.")
        st.number_input("Seed (optional)", min_value=0, max_value=MAX_SEED, value=None, step=1, key="demo_seed",
                        help="Leave empty for new data. Enter a seed from an earlier load to get the same data.")
        if has_data:
            st.checkbox("Replace my data (a copy is kept)", key="demo_confirm")
        st.button("Load demo data", key="demo_load", on_click=_on_load, args=(today,))
        if st.session_state.pop(WARNING_KEY, False):
            st.warning("Tick the box to replace your data.")


def _on_load(today: datetime.date) -> None:
    """Button callback: runs before the rerun, so it can untick the confirmation box."""
    files = _data_files()
    if any(f.exists() for f in files) and not st.session_state.get("demo_confirm", False):
        st.session_state[WARNING_KEY] = True
        return
    seed = st.session_state.get("demo_seed")
    chosen = int(seed) if seed is not None else random.SystemRandom().randint(0, MAX_SEED)
    data = generate(chosen, today, DEMO_MONTHS)
    backed_up = load_demo_data(data, files)
    first = min(t.date for t in data.transactions)
    message = (f"Loaded demo data (seed {chosen}): {len(data.transactions)} transactions "
               f"from {first:%B %Y} to {today:%B %Y}.")
    if backed_up:
        message += f" Your previous data was copied to {', '.join(p.name for p in backed_up)}."
    flash(message)
    st.session_state["demo_confirm"] = False


def load_demo_data(data: DemoData, files: Optional[List[Path]] = None) -> List[Path]:
    """Replace the data files with ``data``; return the backup copies made of existing files.

    Budgets and recurring rules are removed, so the demo starts from its
    transactions alone.
    """
    files = files if files is not None else _data_files()
    backups: List[Path] = []
    for path in files:
        if path.exists():
            backup = path.with_name(path.stem + BACKUP_SUFFIX)
            shutil.copy2(path, backup)
            backups.append(backup)
    transactions_file = files[0]
    for path in files[1:]:
        path.unlink(missing_ok=True)
    repo = JsonTransactionRepository(path=transactions_file)
    for txn in data.transactions:
        repo.add(txn)
    repo.save()
    return backups


def _data_files() -> List[Path]:
    """The data files, transactions first."""
    folder = services.data_dir()
    return [folder / services.TRANSACTIONS_FILE, folder / services.BUDGETS_FILE,
            folder / services.RECURRING_RULES_FILE]
