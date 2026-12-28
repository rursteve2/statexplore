"""Shared guard for GUI tests: Python's collector runs on the GUI thread only, as main() arranges it. Without it a collection
can fall on a drawing thread and destroy window objects there, which ends the process (suite of record, 28 December 2026)."""
from __future__ import annotations

import gc

import pytest


@pytest.fixture(autouse=True)
def collector_guard(qapp):
    from statexplore.gui import gui_gc

    gui_gc.install()
    yield
    gui_gc.uninstall()
    gc.collect()                                                           # what is left goes here, on the GUI thread
