"""Application Testing Adapter test seam (QA build only; adapter v0.2.1, qa/ata_adapter).

The seam must run only on an explicit first argument `--ata-pilot`, accept only the eight fixed case IDs and the
pinned canonical input bytes, offer no code/R injection option, and leave normal launch, --selftest and
--acceptance unchanged.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from statexplore import __main__ as app_main
from statexplore import ata_pilot

ROOT = Path(__file__).resolve().parents[1]


def test_seam_module_is_the_reviewed_adapter_worker():
    assert (ROOT / "src/statexplore/ata_pilot.py").read_bytes() == \
        (ROOT / "qa/ata_adapter/worker/pilot_worker.py").read_bytes()


def test_pyinstaller_spec_bundles_the_seam():
    assert '"statexplore.ata_pilot"' in (ROOT / "packaging/statexplore.spec").read_text(encoding="utf-8")


def test_dispatch_only_on_first_argument(monkeypatch):
    seen = []
    monkeypatch.setattr(ata_pilot, "main", lambda argv: seen.append(argv) or 7)
    monkeypatch.setattr(sys, "argv", ["StatExplore.exe", "--ata-pilot", "--case", "ATA-001"])
    assert app_main.main() == 7 and seen == [["--case", "ATA-001"]]


@pytest.mark.parametrize("argv,expected", [
    (["StatExplore.exe", "--selftest", "--ata-pilot"], "selftest"),
    (["StatExplore.exe", "--acceptance", "--ata-pilot"], "acceptance"),
    (["StatExplore.exe", "--selftest"], "selftest"),
])
def test_existing_modes_unchanged(monkeypatch, argv, expected):
    calls = []
    monkeypatch.setattr(ata_pilot, "main", lambda a: calls.append("ata") or 0)
    monkeypatch.setattr(app_main, "selftest", lambda: calls.append("selftest") or 0)
    import statexplore.acceptance as acc
    monkeypatch.setattr(acc, "main", lambda a: calls.append("acceptance") or 0)
    monkeypatch.setattr(sys, "argv", argv)
    assert app_main.main() == 0 and calls == [expected]


def test_only_fixed_options_and_cases(capsys):
    assert ata_pilot.main(["--case", "ATA-009", "--dataset", "x", "--out", "y", "--rscript", "z", "--rlib", "w"]) == 2
    for extra in (["--code", "q()"], ["--expr", "1"], ["--script", "x.R"]):
        assert ata_pilot.main(["--case", "ATA-001", "--dataset", "x", "--out", "y", "--rscript", "z", "--rlib", "w",
                               *extra]) == 2
    assert ata_pilot.CASES == tuple(f"ATA-{i:03}" for i in range(1, 9)) + ("ATA-R01",) + \
        tuple(f"ATA-{i}" for i in range(101, 115)) + ("ATA-R02",) + \
        tuple(f"ATA-{i}" for i in range(201, 216))                          # + 1.4 cases + 1.5.0 C/D cases + 1.6.0 (ATA-207..209) + 1.7.0 (ATA-210..213) + 1.8.0 (ATA-214, ATA-215)


def test_usage_error_without_console_returns_2(monkeypatch):
    # The frozen QA exe is windowed (sys.stderr is None); a usage error must exit 2, not raise (modal dialog, hang).
    monkeypatch.setattr(sys, "stderr", None)
    assert ata_pilot.main([]) == 2
    assert ata_pilot.main(["--case", "ATA-001"]) == 2


def test_noncanonical_input_refused_before_any_r(tmp_path):
    data = tmp_path / "input.csv"
    data.write_bytes(b"ID,Group,Score\n1,Control,1\n")
    out = tmp_path / "out"
    rc = ata_pilot.main(["--case", "ATA-001", "--dataset", str(data), "--out", str(out),
                         "--rscript", str(tmp_path / "no_R.exe"), "--rlib", str(tmp_path)])
    status = json.loads((out / "worker_status.json").read_text(encoding="utf-8"))
    assert rc == 1 and status["status"] == "ERROR" and status["message"] == "fixture hash mismatch"
    assert sorted(p.name for p in out.iterdir()) == ["worker_status.json"]


def test_existing_output_directory_refused(tmp_path):
    (tmp_path / "old.json").write_bytes(b"{}")
    rc = ata_pilot.main(["--case", "ATA-001", "--dataset", "x", "--out", str(tmp_path), "--rscript", "z",
                         "--rlib", "w"])
    assert rc == 3 and sorted(p.name for p in tmp_path.iterdir()) == ["old.json"]  # no exception (windowed exe)


def test_dataset_pins_match_the_adapter_case_map():
    import csv
    cases = {}
    for m in ("Pilot_Case_Map.csv", "Refusal_Case_Map.csv", "x14/X14_Case_Map.csv",   # + ATA-R01, + ATA-CONTRACT-1.4
              "x15/X15_Case_Map.csv", "x16/X16_Case_Map.csv",                         # + ATA-CONTRACT-1.5.0 / 1.6.0 (synthetic fixtures)
              "x17/X17_Case_Map.csv", "x18/X18_Case_Map.csv"):                        # + ATA-CONTRACT-1.7.0 / 1.8.0
        with (ROOT / "qa/ata_adapter/reference" / m).open(newline="", encoding="utf-8") as f:
            cases.update({r["case_id"]: r["dataset_sha256"] for r in csv.DictReader(f)})
    assert ata_pilot.DATASET_HASHES == cases
    assert all(len(h) == 64 and int(h, 16) >= 0 for h in cases.values())  # SHA-256 hex digests


# ---- W0 A3 seam (--ata-gui): same guarantees as --ata-pilot ---------------------------------------------------------
def test_gui_seam_module_is_the_reviewed_adapter_worker():
    assert (ROOT / "src/statexplore/ata_gui.py").read_bytes() == (ROOT / "qa/ata_adapter/worker/gui_worker.py").read_bytes()
    assert '"statexplore.ata_gui"' in (ROOT / "packaging/statexplore.spec").read_text(encoding="utf-8")


def test_gui_dispatch_only_on_first_argument(monkeypatch):
    from statexplore import ata_gui
    seen = []
    monkeypatch.setattr(ata_gui, "main", lambda argv: seen.append(argv) or 5)
    monkeypatch.setattr(sys, "argv", ["StatExplore.exe", "--ata-gui", "--case", "ATA-002"])
    assert app_main.main() == 5 and seen == [["--case", "ATA-002"]]
    calls = []
    monkeypatch.setattr(app_main, "selftest", lambda: calls.append("selftest") or 0)
    monkeypatch.setattr(sys, "argv", ["StatExplore.exe", "--selftest", "--ata-gui"])
    assert app_main.main() == 0 and calls == ["selftest"] and seen == [["--case", "ATA-002"]]


def test_gui_seam_fixed_options_and_usage_errors(monkeypatch):
    from statexplore import ata_gui
    base = ["--dataset", "x", "--out", "y", "--rscript", "z", "--rlib", "w"]
    assert ata_gui.main(["--case", "ATA-009", *base]) == 2
    for extra in (["--code", "q()"], ["--expr", "1"]):
        assert ata_gui.main(["--case", "ATA-001", *base, *extra]) == 2
    assert ata_gui.CASES == ata_pilot.CASES
    monkeypatch.setattr(sys, "stderr", None)
    assert ata_gui.main([]) == 2


def test_gui_seam_refuses_existing_output_and_noncanonical_input(tmp_path, monkeypatch):
    import os
    from statexplore import ata_gui
    for k in ("STATEXPLORE_RSCRIPT", "STATEXPLORE_R_LIB", "QT_QPA_PLATFORM"):   # never leak into later tests
        monkeypatch.setenv(k, os.environ.get(k, "")) if k in os.environ else monkeypatch.delenv(k, raising=False)
    (tmp_path / "out").mkdir()
    assert ata_gui.main(["--case", "ATA-001", "--dataset", str(tmp_path / "d.csv"), "--out", str(tmp_path / "out"),
                         "--rscript", "z", "--rlib", "w"]) == 3
    data = tmp_path / "d.csv"
    data.write_bytes(b"ID,Group,Score\n1,Control,1\n")
    assert ata_gui.main(["--case", "ATA-001", "--dataset", str(data), "--out", str(tmp_path / "new"),
                         "--rscript", "z", "--rlib", "w", "--offscreen"]) == 1
    status = json.loads((tmp_path / "new" / "gui_status.json").read_text(encoding="utf-8"))
    assert status["status"] == "ERROR" and "fixture hash mismatch" in status["message"]
    assert os.environ.get("STATEXPLORE_R_LIB") != str(Path("w").resolve())   # refused before the environment changed


def test_gui_seam_isolates_every_qsettings_object(tmp_path, monkeypatch):
    """FABLE-W0-05-01 / R6-01: module-level AND function-local QSettings of the application use the INI file."""
    import PySide6.QtCore as qc
    from statexplore import ata_gui
    import statexplore.gui.settings as gs                        # alpha.6: the one settings factory (app_settings)
    monkeypatch.setattr(qc, "QSettings", qc.QSettings)          # restored after the test
    monkeypatch.setattr(gs, "QSettings", gs.QSettings)
    ini = str(tmp_path / "settings.ini")
    ata_gui.isolate_settings(ini)
    from PySide6.QtCore import QSettings as local_import        # what function-local imports in the pages get
    for obj in (local_import("StatExplore", "StatExplore"), gs.QSettings("StatExplore", "StatExplore"), gs.app_settings()):
        assert Path(obj.fileName()).resolve() == Path(ini).resolve()
        obj.setValue("probe", 1)
        obj.sync()
    assert "probe" in Path(ini).read_text(encoding="utf-8")


# ---- v1.5.0: the frozen seam of the adapter 0.10.0 cases ATA-216 ... ATA-219 ----------------------------------------------
def test_x19_seam_module_is_the_reviewed_adapter_worker():
    assert (ROOT / "src/statexplore/ata_pilot_x19.py").read_bytes() == \
        (ROOT / "qa/ata_adapter/worker/pilot_worker_x19.py").read_bytes()
    assert '"statexplore.ata_pilot_x19"' in (ROOT / "packaging/statexplore.spec").read_text(encoding="utf-8")


def test_x19_dispatch_only_on_first_argument(monkeypatch):
    from statexplore import ata_pilot_x19

    seen = []
    monkeypatch.setattr(ata_pilot_x19, "main", lambda argv: seen.append(argv) or 7)
    monkeypatch.setattr(ata_pilot, "main", lambda argv: seen.append(("base", argv)) or 9)
    monkeypatch.setattr(sys, "argv", ["StatExplore.exe", "--ata-pilot-x19", "--case", "ATA-216"])
    assert app_main.main() == 7 and seen == [["--case", "ATA-216"]]


def test_x19_only_fixed_options_and_cases():
    from statexplore import ata_pilot_x19

    assert ata_pilot_x19.main(["--case", "ATA-215", "--dataset", "x", "--out", "y", "--rscript", "z", "--rlib", "w"]) == 2
    assert ata_pilot_x19.main(["--case", "ATA-216", "--dataset", "x", "--out", "y", "--rscript", "z", "--rlib", "w",
                               "--code", "q()"]) == 2
