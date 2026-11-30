# PyInstaller spec for the self-contained ATA controller (separate runtime from StatExplore.exe).
# Build: python launcher/build_kit.py   (from qa/ata_adapter)
import os
from pathlib import Path

root = Path(SPECPATH).parent
a = Analysis(
    [str(root / "launcher" / "ata_controller.py")],
    pathex=[str(root), str(root / "reference")],
    # reference CSVs go to reference/ (read by controller/adapter.py via ROOT/'reference') and to the bundle root
    # (read by the top-level modules verify_design.py / compare_frozen_anchors.py via their own folder)
    datas=[(str(root / "reference" / n), dest) for n in
           ("Pilot_Case_Map.csv", "Pilot_Reference_Keys.csv", "Pilot_Expected_Input_Rosters.csv",
            "Pilot_Expected_Input_Summary.csv", "Accepted_R_Package_Lock.json", "Refusal_Case_Map.csv") for dest in ("reference", ".")]
          # W0 frozen contract and SUP-1 / PF034C-R1 references (read by controller/contract.py via ROOT/'reference')
          + [(str(root / "reference" / "contracts" / "ATA_Contract_v1.csv"), "reference/contracts"),
             (str(root / "reference" / "sup1" / "ATA_SUP1_expected.csv"), "reference/sup1"),
             # controller digest of the reviewed source (launcher/build_kit.py; read by controller.adapter.controller_digest)
             (os.environ["ATA_CONTROLLER_DIGEST_FILE"], ".")],
    hiddenimports=["controller.adapter", "controller.review", "controller.contract",
                   "verify_design", "compare_frozen_anchors"],
    excludes=["tkinter", "pytest", "PySide6", "pandas", "matplotlib", "statexplore"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ATA_Controller", console=True)
coll = COLLECT(exe, a.binaries, a.datas, name="ATA_Controller")
