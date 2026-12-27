"""Workstream meta (v1.8.0): the Meta-analysis workspace page (gui/meta/page.py). Only a GUI_PAGES entry: refusal ids live in
analysis/meta/refusals.py."""
from __future__ import annotations

from statexplore.extensions import PageEntry

GUI_PAGES = [PageEntry("Meta-analysis", "statexplore.gui.meta.page:MetaPage", after="CFA / SEM")]
