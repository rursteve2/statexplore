# PyInstaller spec for the self-contained ATA controller (separate runtime from StatExplore.exe).
# Build: python launcher/build_kit.py   (from qa/ata_adapter)
import os
from pathlib import Path

root = Path(SPECPATH).parent
a = Analysis(
    [str(root / "launcher" / "ata_controller.py")],
    pathex=[str(root), str(root / "reference"), str(root / "reference" / "contracts")],
    # reference CSVs go to reference/ (read by controller/adapter.py via ROOT/'reference') and to the bundle root
    # (read by the top-level modules verify_design.py / compare_frozen_anchors.py via their own folder)
    datas=[(str(root / "reference" / n), dest) for n in
           ("Pilot_Case_Map.csv", "Pilot_Reference_Keys.csv", "Pilot_Expected_Input_Rosters.csv",
            "Pilot_Expected_Input_Summary.csv", "Accepted_R_Package_Lock.json", "Refusal_Case_Map.csv") for dest in ("reference", ".")]
          # W0 frozen contract and SUP-1 / PF034C-R1 references (read by controller/contract.py via ROOT/'reference')
          + [(str(root / "reference" / "contracts" / "ATA_Contract_v1.csv"), "reference/contracts"),
             (str(root / "reference" / "sup1" / "ATA_SUP1_expected.csv"), "reference/sup1")]
          # ATA-CONTRACT-1.4 / 1.4.1 / 1.4.2 / 1.4.3 files (read by controller/x14.py via ROOT/'reference'; adapter 0.4.4:
          # missing from the 0.4.0-0.4.3 kits, whose frozen controller could therefore not run the new cases)
          + [(str(root / "reference" / "contracts" / n), "reference/contracts") for n in
             ("ATA_Contract_v1_4.csv", "ATA_Contract_v1_4_1.csv", "ATA_Contract_v1_4_2.csv", "ATA_Contract_v1_4_3.csv")]
          + [(str(root / "reference" / "x14" / n), "reference/x14") for n in
             ("ATA_X14_expected.csv", "ATA_X142_glm_expected.csv", "ATA_X143_glm_expected.csv", "ATA_X14_rosters.csv",
              "ATA_X14_boot_draws.csv", "X14_Case_Map.csv")]
          # ATA-CONTRACT-1.5.0 files (adapter 0.5.0; read by controller/x15.py via ROOT/'reference'): contract, dual-leg
          # references, case map and the committed synthetic fixtures (copied into each case folder by the controller)
          + [(str(root / "reference" / "contracts" / "ATA_Contract_v1_5_0.csv"), "reference/contracts")]
          + [(str(root / "reference" / "x15" / n), "reference/x15") for n in ("ATA_X15_expected.csv", "X15_Case_Map.csv")]
          + [(str(root / "reference" / "x15" / "fixtures" / n), "reference/x15/fixtures") for n in
             ("x15_screening.csv", "x15_assistant_paths.csv", "x15_studio.csv", "x15_lm.csv", "x15_counts.csv")]
          # ATA-CONTRACT-1.6.0 files (adapter 0.6.0; controller/x16.py) and the candidate runtime inventory (controller/runtime.py)
          + [(str(root / "reference" / "contracts" / "ATA_Contract_v1_6_0.csv"), "reference/contracts"),
             (str(root / "reference" / "contracts" / "ATA_Contract_v1_6_0_gui.csv"), "reference/contracts"),
             (str(root / "reference" / "x16" / "X16_Case_Map.csv"), "reference/x16")]
          + [(str(root / "reference" / "runtime" / n), "reference/runtime") for n in
             ("Candidate_Runtime_Inventory_1.4.0-alpha.6.json", "Candidate_Runtime_Inventory_1.4.0-alpha.7.json",
              "Approved_R_Package_Additions_1.4.0-alpha.6.csv",
              # adapter 0.10.0 / 0.10.1: the 1.5.0 candidate runtime rule (controller/runtime.py; unchanged for v1.5.1)
              "Candidate_Runtime_Inventory_1.5.0.json", "Approved_R_Package_Additions_1.5.0.csv",
              # adapter 0.11.0 / 0.11.1 / 0.11.2 / 0.11.3: the 1.6.0 candidate runtime rule (+ GLMMadaptive 0.9-9, OWN-160-05; unchanged for v1.6.1 / v1.6.2 / v1.6.3)
              "Candidate_Runtime_Inventory_1.6.0.json", "Approved_R_Package_Additions_1.6.0.csv",
              # adapter 0.12.0 / 0.12.1: the 1.7.0 candidate runtime rule (+ lavaan, pbivnorm, quadprog, semTools, OWN-170-05; unchanged for v1.7.1)
              "Candidate_Runtime_Inventory_1.7.0.json", "Approved_R_Package_Additions_1.7.0.csv",
              # adapter 0.13.0: the 1.8.0 candidate runtime rule (+ metafor, metadat, mathjaxr, pbapply, digest, OWN-180-05)
              "Candidate_Runtime_Inventory_1.8.0.json", "Approved_R_Package_Additions_1.8.0.csv",
              # adapter 0.14.0: the 1.9.0 candidate runtime rule (+ pscl, OWN-190-03)
              "Candidate_Runtime_Inventory_1.9.0.json", "Approved_R_Package_Additions_1.9.0.csv")]
          # ATA-CONTRACT-1.7.0 files (adapter 0.7.0; controller/x17.py, x17gui.py) and the archived alpha.3 ATA-108 result
          + [(str(root / "reference" / "contracts" / "ATA_Contract_v1_7_0.csv"), "reference/contracts"),
             (str(root / "reference" / "contracts" / "ATA_Contract_v1_7_0_gui.csv"), "reference/contracts"),
             (str(root / "reference" / "x17" / "X17_Case_Map.csv"), "reference/x17"),
             (str(root / "reference" / "x17" / "fixtures" / "ATA-108_alpha3_result.json"), "reference/x17/fixtures")]
          # ATA-CONTRACT-1.8.0 files (adapter 0.8.0 / 0.9.0; controller/x18.py, x18gui.py) and its two synthetic inputs
          + [(str(root / "reference" / "contracts" / "ATA_Contract_v1_8_0.csv"), "reference/contracts"),
             (str(root / "reference" / "contracts" / "ATA_Contract_v1_8_0_gui.csv"), "reference/contracts"),
             (str(root / "reference" / "x18" / "X18_Case_Map.csv"), "reference/x18")]
          + [(str(root / "reference" / "x18" / "fixtures" / n), "reference/x18/fixtures") for n in ("x18_clm.csv", "x18_teach_a.csv")]
          # ATA-CONTRACT-1.9.0 files (adapter 0.10.0, unchanged in 0.10.1; controller/x19.py): contract, case map, inputs and pinned references
          + [(str(root / "reference" / "contracts" / "ATA_Contract_v1_9_0.csv"), "reference/contracts"),
             (str(root / "reference" / "x19" / "X19_Case_Map.csv"), "reference/x19")]
          + [(str(root / "reference" / "x19" / "fixtures" / n), "reference/x19/fixtures") for n in
             ("x19_pool_inputs.json", "x19_pf07_long.csv", "x19_edu_basic.csv", "x19_prec_values.csv", "x19_prec_v14_golden.json",
              "pf06_cases.json", "pf06_expected.csv", "pf06_pf043_fits.json", "pf07_data.csv", "pf07_completions.csv",
              "pf07_expected.csv", "pf07_adverse.json", "pf15_cases.json")]
          # ATA-CONTRACT-1.10.0 files (adapter 0.11.0, unchanged in 0.11.1 / 0.11.2 / 0.11.3; controller/x20.py): contract, case map, check table, inputs, pinned references
          + [(str(root / "reference" / "contracts" / "ATA_Contract_v1_10_0.csv"), "reference/contracts")]
          + [(str(root / "reference" / "x20" / n), "reference/x20") for n in ("X20_Case_Map.csv", "X20_Checks.csv", "X20_References.csv")]
          + [(str(p), "reference/x20/fixtures") for p in sorted((root / "reference" / "x20" / "fixtures").glob("x20_*.json"))]
          + [(str(p), "reference/x20/refs") for p in sorted((root / "reference" / "x20" / "refs").iterdir())]
          # ATA-CONTRACT-1.11.0 files (adapter 0.12.0, unchanged in 0.12.1, 0.13.0, 0.13.1 and 0.14.0; controller/x21.py): contract, case map, check table, inputs, pinned oracle references
          + [(str(root / "reference" / "contracts" / "ATA_Contract_v1_11_0.csv"), "reference/contracts")]
          + [(str(root / "reference" / "x21" / n), "reference/x21") for n in ("X21_Case_Map.csv", "X21_Checks.csv", "X21_References.csv")]
          + [(str(p), "reference/x21/fixtures") for p in sorted((root / "reference" / "x21" / "fixtures").glob("x21_*.json"))]
          + [(str(p), "reference/x21/refs") for p in sorted((root / "reference" / "x21" / "refs").iterdir())]
          + [
             # controller digest of the reviewed source (launcher/build_kit.py; read by controller.adapter.controller_digest)
             (os.environ["ATA_CONTROLLER_DIGEST_FILE"], ".")],
    hiddenimports=["controller.adapter", "controller.review", "controller.contract", "controller.x14", "controller.display",
                   "controller.pf034c", "controller.x15", "controller.x16", "controller.x16gui", "controller.x17", "controller.x17gui", "controller.x18", "controller.x18gui", "controller.x19", "controller.x20", "controller.x21", "controller.runtime", "build_contract_x14",
                   "verify_design", "compare_frozen_anchors"],
    excludes=["tkinter", "pytest", "PySide6", "pandas", "matplotlib", "statexplore"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ATA_Controller", console=True)
coll = COLLECT(exe, a.binaries, a.datas, name="ATA_Controller")
