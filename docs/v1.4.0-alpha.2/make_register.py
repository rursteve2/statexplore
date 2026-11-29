"""Build the v1.4.0-alpha.2 defect register and requirement traceability from the ACTUAL JUnit results of the final runs.

Outputs (earlier registers are never rewritten):
  defect_register_v1.4.0-alpha.2.csv   AUD140A1-01 gated per runtime (pandas 2.2.3 / 2.3.3 / 3.1.1), the provenance
                                       item, V140A2-D* (independent second-opinion review), the nonblocking
                                       observations (proposals, not in scope), then every v1.4.0-alpha.1 row re-gated
                                       on this build (rules of docs/v1.4.0-alpha.1/make_register.py)
  traceability_v1.4.0-alpha.2.csv      one row per (requirement, runtime, EXACT JUnit node id) with its status
Gate for AUD140A1-01 per runtime: PASS = at least one node passed, none failed, and every skip carries a DECLARED reason
(the no-op control arm, or "copy-on-write is always on" on pandas >= 3); any other skip = PARTIAL.
Usage: python make_register.py --main <full junit on the bundled runtime> --rt <label>=<junit> [--rt ...]"""
import argparse
import csv
import importlib.util
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("reg140a1", HERE.parent / "v1.4.0-alpha.1" / "make_register.py")
reg140a1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reg140a1)
reg136, reg135 = reg140a1.reg136, reg140a1.reg135

T = "tests/test_v140a2.py::"
EV = "docs/v1.4.0-alpha.2/evidence/"
OK = "not needed (fixed and tested)"
DECLARED_SKIPS = ("no-op control", "copy-on-write is always on")

AUD = ("AUD140A1-01", "P2 (P1 if a supported workflow exposed stale worker data; none found)",
       "independent alpha.1 identity compatibility probe (pandas 2.2.3, copy-on-write off)",
       "write through d.raw['num'].to_numpy() succeeded; content / view id unchanged; worker CSV reused (2 -> 2 calls). "
       "Reproduced verbatim on alpha.1 src with pandas 2.2.3 (red), green on 3.1.1 - " + EV + "red_probe_pd223.txt, "
       + EV + "red_probe_pd311.txt. Root cause: freeze set read-only on block views only; the pandas-2 item-cache "
       "Series and the writeable base array were writeable aliases. Not reachable through the GUI.",
       "freeze installs a private deep copy (values, index, column labels) whose owned buffers are read-only; digest "
       "cache requires every array of each buffer's base chain read-only; unrecognised extension storage is never "
       "cached (fail closed); kit case I +3 checks (SX-ACC-1.4.0a2-1, 173). Declared range pandas>=2.2 kept and "
       "verified (no narrower support proposal needed)",
       [T + "test_aud140a1_01_"],
       EV + "green_probe_pd223.txt; " + EV + "v140a2_pd*_base_junit.xml (red); " + EV + "v140a2_pd*_new_junit.xml",
       "pandas 2.x source installs: to_csv / merge / concat(axis=1) / memory_usage(deep=True) directly on ds.raw with "
       "python-string columns raise (read-only object buffer; pre-existing since alpha.1); production uses "
       "analysis_frame(). Private pandas internals (e.g. writing Index._data of Arrow labels) can corrupt a frame; "
       "identity then fails loudly (KeyError), never stale.")

PROV = ("PROV-A2", "P2", "consolidated acceptance report (provenance reconciliation)",
        "alpha.1: source zip commit 5954deb vs embedded build 0eafea7 (documented, not independently checkable); "
        "clean flag ignored untracked files",
        "tools/sx_provenance.py (archive = commit blobs, src digest archive vs build, build inputs unchanged); "
        "packaging/build.py writes _build.json (full commit, clean incl. untracked build inputs, src digest, runtime); "
        "alpha.2 tag = build commit",
        [T + "test_provenance_"],
        EV + "provenance_alpha1.txt; " + EV + "provenance_alpha2.txt",
        "alpha.1 clean flag cannot be re-proven for untracked files (digest of its build commit equals the archive)")

DISCOVERED = [
    ("V140A2-D1", "P3", "independent second-opinion review (Fable) of the alpha.2 diff, F1",
     "DataFrame.copy(deep=True) shares axis arrays: a non-range index / column labels of the frame handed in stayed "
     "writeable and shared (stale digest for an int index); unreachable from importers (RangeIndex)",
     "freeze deep-copies index and columns; their arrays are in the storage guard and frozen",
     [T + "test_aud140a1_01_index_and_columns_are_private_and_frozen"], ""),
    ("V140A2-D2", "P3", "independent second-opinion review (Fable), F2",
     "an extension array with no known buffer (SparseArray) was cached as frozen; unreachable from importers",
     "unrecognised storage is never cached (re-hashed every time)",
     [T + "test_aud140a1_01_unrecognised_storage_is_never_cached"], ""),
    ("V140A2-D3", "P4", "independent second-opinion review (Fable), F3-F5",
     "provenance tool: zero-file archive could PASS; root-level archive stripped to nothing; unvalidated commit text "
     "passed to git; ignored files digested; CRLF normalised for binaries",
     "source.nonempty check; prefix strip only for a release folder; hex validation + --end-of-options; git ls-files "
     "-co --exclude-standard; CRLF only for text suffixes",
     [T + "test_provenance_rejects_empty_and_hostile_inputs", T + "test_provenance_tree_digest_rules"], ""),
    ("V140A2-D4", "P4", "independent second-opinion review (Fable), F6 (test quality)",
     "3 of 17 attempts were no-ops on the CSV frame; broad except could hide unrelated errors",
     "control arm skips (declared) attempts that do not change a writeable frame; only read-only refusals swallowed",
     [T + "test_aud140a1_01_imported_frame_edit_refused_or_reidentified"], ""),
]

DISCOVERED.append(
    ("V140A2-D5", "P2", "alpha.2 full regression suite under pandas 2.2.3; PRE-EXISTING (same value on alpha.1)",
     "test_v134::test_51h3_bootstrap_matches_fresh_log_oracle: lme4 loglik 0.0145 from the owner refits on pandas 2.2.3 "
     "(" + EV + "G3_base_pd223_51h3.txt); pandas 2.x to_numeric is not correctly rounded: 23 of 69 fixture CSVs imported "
     "other values than on pandas 3 (" + EV + "fixture_identity/)",
     "importers.exact_numeric: to_numeric decides validity, Python float parses (correctly rounded); CSV/Excel text "
     "typing and R Console import; 69/69 fixtures identical on 2.2.3 / 2.3.3 / 3.1.1, bundled-runtime ids unchanged",
     [T + "test_v140a2_import_parses_decimals_correctly_rounded", T + "test_v140a2_exact_numeric_keeps_to_numeric_validity",
      "tests/test_v134.py::test_51h3_bootstrap_matches_fresh_log_oracle"],
     "about 30 ms per 100,000 numeric cells at import"))

PROPOSALS = [
    ("NB-1", "Help > About instruction in the manual guide does not exist", "corrected in "
     "manual_acceptance_v1.4.0-alpha.2.md (title bar / status bar / _build.json); an About dialog is a feature proposal"),
    ("NB-2", "CSV p-value underflow: machine-readable log-domain raw / adjusted p and underflow vs mathematical zero",
     "PROPOSAL for the combined v1.4.0 feature release (subject to scope approval); not changed in alpha.2"),
    ("NB-3", "no-data export consent wording: not anonymized; row-level result evidence remains",
     "PROPOSAL for the combined v1.4.0 feature release (subject to scope approval); not changed in alpha.2"),
]


def junit_detail(path):
    out = {}
    for tc in ET.parse(path).getroot().iter("testcase"):
        name = tc.get("classname", "").replace(".", "/") + ".py::" + tc.get("name")
        if tc.find("failure") is not None or tc.find("error") is not None:
            out[name] = ("FAIL", "")
        elif tc.find("skipped") is not None:
            out[name] = ("SKIPPED", tc.find("skipped").get("message", ""))
        else:
            out[name] = ("PASS", "")
    return out


def gate_runtime(links, det):
    nodes = {k: v for k, v in det.items() if any(k.startswith(t) for t in links)}
    missing = [t for t in links if not any(k.startswith(t) for k in det)]
    if missing or not nodes:
        return "FAIL", "no mapped test in this run: " + "; ".join(missing or links), nodes
    bad = [k for k, (s, _) in nodes.items() if s == "FAIL"]
    if bad:
        return "FAIL", "; ".join(bad), nodes
    odd = [k for k, (s, m) in nodes.items() if s == "SKIPPED" and not any(r in m for r in DECLARED_SKIPS)]
    if odd:
        return "PARTIAL", "undeclared skip: " + "; ".join(odd), nodes
    n_pass = sum(1 for s, _ in nodes.values() if s == "PASS")
    n_skip = sum(1 for s, _ in nodes.values() if s == "SKIPPED")
    return ("PASS" if n_pass else "FAIL"), f"{n_pass} passed, {n_skip} declared skips", nodes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--main", required=True)
    ap.add_argument("--rt", action="append", default=[], help="label=junit.xml")
    a = ap.parse_args()
    res = reg136.junit([a.main])
    reg, trace = [], []

    def row(rid, sev, origin, src, base, fix, links, n, st, det, ev, lim):
        reg.append({"id": rid, "severity": sev, "origin": origin, "source": src, "baseline_reproduction": base,
                    "correction": fix, "mapped_links": "; ".join(links), "exact_tests": n, "result": st,
                    "result_detail": det, "evidence": ev, "remaining_limitation": lim,
                    "approval": OK if st == "PASS" else "REQUIRED"})

    main_detail = junit_detail(a.main)

    def add(rid, sev, origin, src, base, fix, links, ev, lim, note="", declared=False):
        if declared:            # alpha.2 tests: declared skips (no-op control, CoW always on) are not PARTIAL
            st, det, nd = gate_runtime(links, main_detail)
            nodes = {k: v for k, (v, _) in nd.items()}
        else:
            st, det, nodes = reg136.gate(links, res)
        row(rid, sev, origin, src, base, fix, links, len(nodes), st, det, ev, lim + (f" ({note})" if note else ""))
        for k, v in sorted(nodes.items()):
            trace.append({"requirement": rid, "runtime": "bundled", "test_node": k, "status": v})

    def add_rt(rid, sev, src, base, fix, links, ev, lim):
        for spec_ in a.rt:
            label, path = spec_.split("=", 1)
            st, det, nodes = gate_runtime(links, junit_detail(path))
            row(f"{rid} [{label}]", sev, "v1.4.0-alpha.2 finding", src, base, fix, links, len(nodes), st, det, ev,
                lim)
            for k, (v, _) in sorted(nodes.items()):
                trace.append({"requirement": rid, "runtime": label, "test_node": k, "status": v})

    rid, sev, src, base, fix, links, ev, lim = AUD
    add_rt(rid, sev, src, base, fix, links, ev, lim)
    rid, sev, src, base, fix, links, ev, lim = PROV
    add(rid, sev, "v1.4.0-alpha.2 finding", src, base, fix, links, ev, lim, declared=True)
    for rid, sev, src, base, fix, links, lim in DISCOVERED:
        add(rid, sev, "v1.4.0-alpha.2 discovered", src, base, fix, links, "", lim, declared=True)
    for rid, what, disp in PROPOSALS:
        reg.append({"id": rid, "severity": "nonblocking", "origin": "alpha.1 acceptance observation",
                    "source": "consolidated acceptance report", "baseline_reproduction": what, "correction": disp,
                    "mapped_links": "", "exact_tests": 0, "result": "CORRECTED (doc)" if rid == "NB-1" else "PROPOSAL",
                    "result_detail": "", "evidence": "", "remaining_limitation": disp, "approval": "owner scope decision"
                    if rid != "NB-1" else "not needed"})
    for rid, sev, src, base, fix, links, ev, lim in reg140a1.NEW:
        add(rid, sev, "AUD136 (v1.4.0-alpha.1 fix)", src, base, fix, links, ev, lim)
    for rid, sev, src, base, fix, links, lim in reg140a1.DISCOVERED:
        add(rid, sev, "V140-D (v1.4.0-alpha.1 fix)", src, base, fix, links, "", lim)
    for rid, sev, src, base, fix, links, ev, lim in reg136.NEW:
        add(rid, sev, "AUD135 (v1.3.6 fix)", src, base, fix, links, ev, lim)
    for rid, sev, src, base, fix, links, lim in reg136.DISCOVERED:
        add(rid, sev, "V136-D (v1.3.6 fix)", src, base, fix, links, "", lim)
    for rid, sev, src, base, fix, links, ev, lim in reg135.NEW:
        add(rid, sev, "AUD134 (v1.3.5 fix)", src, base, fix, links, ev, lim)
    for rid, sev, src, what, fix, links, lim, _ in reg135.DISCOVERED:
        add(rid, sev, "V135-D (v1.3.5 fix)", src, what, fix, links, "", lim)
    for r in csv.DictReader(open(HERE.parent / "v1.3.6" / "evidence" / "round3_traceability_input.csv", encoding="utf-8")):
        if not (r["origin"].startswith("inherited") or r["origin"].startswith("new (v1.3.4")):
            continue
        rid = r["id"]
        links = reg136.OVERRIDES.get(rid) or [x for x in r["developer_mapping"].split(";") if x.strip().startswith("tests/")]
        origin = "Appendix A (92 inherited)" if r["origin"].startswith("inherited") else "V134 issue group (17)"
        add(rid, r["priority"], origin, "inherited", "", r["requirement"], links, "", "", reg136.NOTE.get(rid, ""))
    for rid, (why, appr) in reg140a1.ENV.items():
        reg.append({"id": rid, "severity": "environment", "origin": "environment", "source": "owner deferral",
                    "baseline_reproduction": "", "correction": "", "mapped_links": "", "exact_tests": 0,
                    "result": "NOT RUN", "result_detail": why, "evidence": "", "remaining_limitation": why,
                    "approval": appr})
    with open(HERE / "defect_register_v1.4.0-alpha.2.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(reg[0]))
        w.writeheader()
        w.writerows(reg)
    with open(HERE / "traceability_v1.4.0-alpha.2.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(trace[0]))
        w.writeheader()
        w.writerows(trace)
    by = Counter((r["origin"], r["result"]) for r in reg)
    for k in sorted(by):
        print(f"{k[0]:34s} {k[1]:16s} {by[k]}")
    fails = [r["id"] for r in reg if r["result"] in ("FAIL", "PARTIAL")]
    print(f"{len(reg)} register rows, {len(trace)} exact test links; FAIL/PARTIAL: {fails or 'none'}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
