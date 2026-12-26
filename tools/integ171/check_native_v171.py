"""Judge the output of native_v171.R (standard library only).

    python check_native_v171.py <native.json> <reference folder tests/fixtures/v171/num/expected, or - >

Part 1 (AUD170 cases): the engine cannot use the inputs that the application must refuse or flag (an item absent in one group), can
use the accepted ones with every row, and gives the same chi-square when one item is multiplied by 10. Part 2: the engine's values
against the independent references of v1.7.1, configural step, relative tolerance 1e-6 (ML / MLR) and 1e-5 (WLSMV). With `-` part 2
is reported as NOT RUN and the exit code is 1: the freeze needs both parts.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

FIML_KEYS = {"standard": ("npar", "df", "chisq", "logl", "cfi", "tli", "rmsea", "srmr"), "scaled": ("chisq.scaled", "chisq.scaling.factor", "cfi.scaled",
                                                                                                    "tli.scaled", "rmsea.scaled")}
WLS_KEYS = ("npar", "df", "chisq", "chisq.scaled")


def near(a, b, rel: float) -> bool:
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= rel * max(1.0, abs(b))


def aud170(c: dict) -> list[str]:
    bad = []
    for k in ("absent_in_B", "absent_in_A"):
        if c[k]["usable"]:
            bad.append(f"{k}: the engine can use this model, so a refusal would not be justified")
    for k in ("unchanged", "every_row_incomplete", "times_10"):
        if not c[k]["usable"] or c[k].get("n") != 1200:
            bad.append(f"{k}: not usable with 1,200 rows: {c[k]}")
    if not bad and not near(c["times_10"]["measures"]["chisq"], c["unchanged"]["measures"]["chisq"], 1e-6):
        bad.append("times_10: another chi-square than the unchanged data")
    return bad


def numbers(got: dict, folder: Path) -> list[str]:
    ref = json.loads((folder / "ml_num_fiml.json").read_text(encoding="utf-8"))["configural"]
    m, bad = got["num_fiml_mlr"].get("measures", {}), []
    for part, keys in FIML_KEYS.items():
        bad += [f"num_fiml MLR {k}: {m.get(k)} against {ref[part][k]}" for k in keys if not near(m.get(k), ref[part][k], 1e-6)]
    ordinal = json.loads((folder / "wls_num_ordinal.json").read_text(encoding="utf-8"))
    for par in ("delta", "theta"):
        m, want = got[f"num_ordinal_{par}"].get("measures", {}), ordinal[par]["steps"]["configural"]["fit"]
        bad += [f"num_ordinal {par} {k}: {m.get(k)} against {want[k]}" for k in WLS_KEYS if not near(m.get(k), want[k], 1e-5)]
    return bad


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    d = json.loads(Path(a[0]).read_text(encoding="utf-8"))
    one = aud170(d["aud170"])
    two = numbers(d["num"], Path(a[1])) if a[1] != "-" and "num" in d else ["NOT RUN: no reference folder or no values"]
    for name, bad in (("AUD170 cases", one), ("numerical references", two)):
        print(f"{name}: {'PASS' if not bad else 'NOT PASSED'}")
        for b in bad:
            print("  " + b)
    for k in ("times_1e200", "times_1e_200", "genuine_dependency"):       # recorded, not judged
        print(f"  engine on {k}: usable {d['aud170'][k]['usable']}, {str(d['aud170'][k].get('error', d['aud170'][k].get('warnings')))[:160]}")
    return 0 if not one and not two else 1


if __name__ == "__main__":
    sys.exit(main())
