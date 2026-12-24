"""Workstream gui (v1.7.0 group A interface): the CFA / SEM workspace page (gui/sem/page.py). Only a GUI_PAGES entry:
SEM refusal ids live in analysis/sem/refusals.py (docs/v1.7.0/SEM_API.md), not in the v1.6.0 REFUSALS hook."""
from __future__ import annotations

from statexplore.extensions import PageEntry

GUI_PAGES = [PageEntry("CFA / SEM", "statexplore.gui.sem.page:SemPage", after="Factor Analysis")]
