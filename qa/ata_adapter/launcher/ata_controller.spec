# PyInstaller spec for the self-contained ATA controller (separate runtime from StatExplore.exe).
# Build: python launcher/build_kit.py   (from qa/ata_adapter)
from pathlib import Path

root = Path(SPECPATH).parent
a = Analysis(
    [str(root / "launcher" / "ata_controller.py")],
    pathex=[str(root), str(root / "reference")],
    # reference CSVs go to reference/ (read by controller/adapter.py via ROOT/'reference') and to the bundle root
    # (read by the top-level modules verify_design.py / compare_frozen_anchors.py via their own folder)
    datas=[(str(root / "reference" / n), dest) for n in
           ("Pilot_Case_Map.csv", "Pilot_Reference_Keys.csv", "Pilot_Expected_Input_Rosters.csv",
            "Pilot_Expected_Input_Summary.csv", "Accepted_R_Package_Lock.json") for dest in ("reference", ".")],
    hiddenimports=["controller.adapter", "controller.review", "controller.supplemental",
                   "verify_design", "compare_frozen_anchors", "scipy.stats"],
    excludes=["tkinter", "pytest", "PySide6", "pandas", "matplotlib", "statexplore"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ATA_Controller", console=True)
coll = COLLECT(exe, a.binaries, a.datas, name="ATA_Controller")
