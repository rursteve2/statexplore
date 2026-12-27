"""Acceptance case of SX-ACC-1.8.0-1 (v1.8.0): X180, the meta-analysis workspace, executed inside the application that runs the kit
(the frozen executable for a kit run, with its bundled R and metafor). Expected numbers are the independent reference values of
tests/fixtures/v180/reference (x180_data), made without metafor and without this program. Tolerances are those of the validation
plan: 1e-10 for direct algebra, 1e-6 x max(1, |reference|) for fitted values, exact for states, k, df and refusal ids.
The page, its Stop button and the plots need a window and are not part of X180.

  X180.inputs.pinned          embedded inputs and references equal their SHA-256
  X180.packages.bundled       metafor 5.2-1 and its four companions load from the program's own libraries, nothing from outside
  X180.effects.direct         study effects and variances: RR, OR, RD, MD, Hedges g
  X180.pool.random            REML, modified Knapp-Hartung, prediction interval, Q, I2, tau2: five measures and generic data
  X180.pool.comparisons       DerSimonian-Laird, plain Knapp-Hartung, normal limits, common effect beside the main result
  X180.pool.few_studies       two and four studies: no prediction interval; five: one; identical effects: plain Knapp-Hartung withheld
  X180.pool.tail              a very small p value keeps its logarithm
  X180.mh.estimates           Mantel-Haenszel RR and OR; studies with events in every patient left out and compared
  X180.sparse.pause           a zero cell pauses; the 0.5 sensitivity is labelled and leaves the counts unchanged
  X180.edge.refused           Z04 to Z15, Z19 to Z21, Z23: refused by id before R starts, data unchanged
  X180.edge.zero_variance     Z02 and Z03: only the affected studies are left out, after confirmation
  X180.edge.single_study      Z22: the study's own result, no pooled output
  X180.edge.reversed          Z24: reciprocal ratios, limits change places, same Q and tau2
  X180.moderators             regression, two and three subgroups; a group of one study has no test
  X180.withheld_tests         Z16 to Z18: the test is withheld by id, the pooled result still runs
  X180.leave_one_out          twelve refits
  X180.egger                  regression test for mean differences only
  X180.failure.recovers       a fit that does not converge gives no numbers; the next fit is identical to the first
  X180.script.replays         the complete R script in a new R session gives the same digits
  X180.project.format6        save and reopen; a change makes the result out of date, undo makes it current; older file backed up
"""
from __future__ import annotations

import json
import math

from . import x180_data as D
from .cases_a7 import _guarded
from .cases_v170 import _State

PACKAGES = {"metafor": "5.2.1", "metadat": "1.6.0", "mathjaxr": "2.0.0", "pbapply": "1.7.5", "digest": "0.6.39"}
BIN = {"study": "study", "event_t": "event_T", "total_t": "total_T", "event_c": "event_C", "total_c": "total_C"}
CON = {"study": "study", "mean_t": "mean_T", "sd_t": "sd_T", "n_t": "n_T", "mean_c": "mean_C", "sd_c": "sd_C", "n_c": "n_C"}
FIVE = [("restraints", "RR"), ("restraints", "OR"), ("restraints", "RD"), ("continuous", "MD"), ("continuous", "SMD")]
ALGEBRA, FITTED = 1e-10, 1e-6
# input, measure, settings, expected id (rules/MA-046_to_069_Z.md)
REFUSED = [("Z04", "RR", {}, "meta.row.count"), ("Z05", "RD", {}, "meta.row.count"), ("Z06", "OR", {}, "meta.row.denominator"),
           ("Z07", "RR", {}, "meta.row.missing"), ("Z08", "RR", {"cohort": "cohort"}, "meta.dep.cohort"),
           ("Z09", "RR", {"time": "days"}, "meta.cmp.time"), ("Z10", "RR", {"outcome": "outcome"}, "meta.cmp.outcome"),
           ("Z11", "RR", {"arm_c": "control_arm_id"}, "meta.dep.control"), ("Z12", "RR", {"design": "design"}, "meta.dep.cluster"),
           ("Z13", "GEN", {}, "meta.row.se"), ("Z14", "GEN", {}, "meta.row.se"), ("Z15", "GEN", {}, "meta.row.not_finite"),
           ("Z19", "SMD", {}, "meta.row.sd"), ("Z20", "SMD", {}, "meta.row.sd_zero"), ("Z20", "MD", {}, "meta.row.se"),
           ("Z21", "MD", {}, "meta.row.arm_size"), ("Z23", "GEN", {}, "meta.fit.no_study")]


class _Meta(_State):
    @property
    def ref(self) -> dict:
        if "ref" not in self.cache:
            self.cache["ref"] = json.loads(D.load("reference.json"))
        return self.cache["ref"]

    def data(self, name: str):
        from ..core.importers import import_file

        p = self.ctx.dir("data") / f"{name}.csv"
        if not p.is_file():
            p.write_bytes(D.load(f"{name}.csv"))
        return import_file(p)

    def run(self, name: str, measure: str, columns: dict | None = None, ds=None, **kw) -> dict:
        """The result contract of one analysis in the bundled R."""
        from ..analysis.meta import engine

        return engine.fit(self.sess, ds if ds is not None else self.data(name), define(measure, columns, **kw))[0].values["meta"]


def define(measure: str, columns: dict | None = None, **kw):
    from ..analysis.meta.model import Synthesis

    kw = {"direction_confirmed": True, "leave_one_out": False, **kw}
    if measure in ("RR", "OR", "RD"):
        return Synthesis(measure=measure, columns={**BIN, **(columns or {})}, **kw)
    if measure in ("MD", "SMD"):
        return Synthesis(kind="continuous", measure=measure, columns={**CON, **(columns or {})}, **kw)
    return Synthesis(kind="generic", measure="GEN", scale="difference", uncertainty="se",
                     columns={"study": "study", "yi": "yi", "se": "se", **(columns or {})}, **kw)


class _Compare:
    """Collects comparisons; one check passes only when every value is inside its tolerance and enough were made."""

    def __init__(self):
        self.n, self.bad, self.worst = 0, [], 0.0

    def near(self, what: str, got, want, tol=FITTED) -> None:
        self.n += 1
        ok = isinstance(got, (int, float)) and math.isfinite(got)
        d = abs(got - want) / max(1.0, abs(want)) if ok else math.inf
        self.worst = max(self.worst, d / tol)
        if not d <= tol:
            self.bad.append(f"{what}: {got} for {want}")

    def same(self, what: str, got, want) -> None:
        self.n += 1
        if got != want:
            self.bad.append(f"{what}: {got!r} for {want!r}")

    def interval(self, what: str, fit: dict, r: dict, tol=FITTED) -> None:
        """Standard error, limits, p value (as logarithm) and, when the reference has one, the prediction interval."""
        if "withheld" in fit:
            self.bad.append(f"{what}: withheld {fit['withheld']['id']}")
            return
        self.near(f"{what} SE", fit["se_used"], r["se"], tol), self.near(f"{what} low", fit["low"], r["ci_lower"], tol)
        self.near(f"{what} high", fit["high"], r["ci_upper"], tol)
        self.near(f"{what} ln p", fit["log10p"][0] * math.log(10), r["ln_p"])
        if "prediction_lower" in r:
            p = fit.get("prediction") or {}
            self.near(f"{what} prediction low", p.get("low"), r["prediction_lower"])
            self.near(f"{what} prediction high", p.get("high"), r["prediction_upper"])
        elif "prediction" in fit:
            self.same(f"{what} prediction", fit["prediction"], None)

    def record(self, check, cid: str, least: int) -> None:
        check(cid, NAME[cid], {"differences": [], "comparisons_at_least": least},
              {"differences": self.bad[:6], "comparisons": self.n}, ok=not self.bad and self.n >= least, kind="app+R",
              tol="1e-10 algebra; 1e-6 x max(1, |ref|) fitted", evidence=f"{self.n} comparisons, largest {self.worst:.3g} of the tolerance")


# ==== checks ============================================================================================================
def _inputs(S, check) -> None:
    import hashlib

    got = {k: hashlib.sha256(D.load(k)).hexdigest() for k in D.SHA256}
    S.inputs_ok = got == D.SHA256
    check("X180.inputs.pinned", NAME["X180.inputs.pinned"], len(D.SHA256), sum(got[k] == v for k, v in D.SHA256.items()))


def _packages(S, check) -> None:
    from pathlib import Path

    from ..rbridge.locate import r_library, r_library_extras

    S.run("restraints", "RR")
    r = S.worker.run("n <- setdiff(loadedNamespaces(), 'base')\nsx_result <- list(home = normalizePath(R.home(), '/'), ver = as.list(sapply(c('metafor', 'metadat', 'mathjaxr', "
                     "'pbapply', 'digest'), function(p) as.character(utils::packageVersion(p)))),"
                     " path = as.list(sapply(n, function(p) normalizePath(getNamespaceInfo(p, 'path'), '/'))))", packages=["metafor"], isolate=False).result
    own = [Path(r["home"]).resolve(), *(Path(p).resolve() for p in (r_library(), *r_library_extras()))]
    outside = sorted(n for n, p in r["path"].items() if not any(o in Path(p).resolve().parents for o in own))
    check("X180.packages.bundled", NAME["X180.packages.bundled"], {"versions": PACKAGES, "outside": []}, {"versions": r["ver"], "outside": outside},
          kind="app+R", evidence=f"loaded: {', '.join(sorted(r['path']))}")


def _effects(S, check) -> None:
    from ..analysis.meta import check as CK

    C = _Compare()
    for name, m in FIVE:
        rows = {r.label: r for r in CK.run(S.data(name), define(m)).rows}
        for x in S.ref["effects"][f"{name}|{m}|none"]:
            r = rows[x["study"]]
            C.near(f"{name} {m} {r.label} y", r.yi, x["yi"], ALGEBRA), C.near(f"{name} {m} {r.label} v", r.vi, x["vi"], ALGEBRA)
    C.record(check, "X180.effects.direct", 80)


def _main(C, what: str, c: dict, r: dict) -> None:
    m = c["main"]
    C.same(f"{what} state", c["state"], "fitted"), C.same(f"{what} k", c["counts"]["k"], r["k"])
    for a, b in (("estimate", "estimate"), ("tau2", "tau2"), ("Q", "Q"), ("I2", "I2_Q")):
        C.near(f"{what} {a}", m[a], r[b])
    C.same(f"{what} Q df", m["Q_df"], r["df"])
    C.interval(what, m, r["modified_kh"])
    for lab, w in zip(r["included"], r["weights"]):
        C.near(f"{what} weight {lab}", next(x["weight"] for x in c["studies"] if x["label"] == lab), w)


def _random(S, check) -> None:
    C = _Compare()
    for name, m in [*FIVE, ("generic", "GEN")]:
        _main(C, f"{name} {m}", S.run(name, m), S.ref["pools"][f"{name}|{m}|none|REML"])
    C.record(check, "X180.pool.random", 120)


def _comparisons(S, check) -> None:
    C = _Compare()
    for name, m in FIVE:
        R = {k: S.ref["pools"][f"{name}|{m}|none|{k}"] for k in ("REML", "DL", "CE")}
        f = {x["id"]: x["fit"] for x in S.run(name, m, sensitivities=("DL", "knha", "z", "common"))["compare"]}
        w = f"{name} {m}"
        C.interval(f"{w} plain KH", f["knha"], R["REML"]["plain_kh"]), C.interval(f"{w} normal", f["z"], R["REML"]["normal"])
        C.near(f"{w} DL tau2", f["DL"]["tau2"], R["DL"]["tau2"]), C.interval(f"{w} DL", f["DL"], R["DL"]["modified_kh"])
        C.near(f"{w} common", f["common"]["estimate"], R["CE"]["estimate"], ALGEBRA), C.interval(f"{w} common", f["common"], R["CE"]["normal"], ALGEBRA)
    C.record(check, "X180.pool.comparisons", 100)


def _few(S, check) -> None:
    C = _Compare()
    for name, shown in (("two_equal", False), ("FX180-k4", False), ("FX180-k5", True)):
        c = S.run(name, "GEN")
        _main(C, name, c, S.ref["pools"][f"{name}|GEN|none|REML"])
        C.same(f"{name} prediction interval", "low" in (c["prediction"] or {}), shown)
    c = S.run("FX180-same", "GEN", sensitivities=("knha",))
    C.same("identical effects tau2", c["main"]["tau2"], 0)
    C.same("identical effects, plain KH", (c["compare"][0]["fit"].get("withheld") or {}).get("id"), "meta.fit.degenerate")
    C.record(check, "X180.pool.few_studies", 30)


def _tail(S, check) -> None:
    C, r = _Compare(), S.ref["pools"]["FX180-tail_common|GEN|none|CE"]
    m = S.run("FX180-tail_common", "GEN", model="common")["main"]
    C.near("ln p", m["log10p"][0] * math.log(10), r["normal"]["ln_p"])
    C.same("p is far below 1e-15", m["log10p"][0] < -15, True)
    C.record(check, "X180.pool.tail", 2)


def _mh(S, check) -> None:
    C = _Compare()
    for case, r in S.ref["mantel_haenszel"].items():
        name, m, which = case.split("|")
        c = S.run(name, m, model="mh")
        f = c["main"] if which == "primary" else next(x["fit"] for x in c["compare"] if x["id"] == "mh_double_all")
        C.same(f"{case} k", f["k"], r["k"])
        for a, b in (("estimate", "estimate"), ("se_used", "se"), ("low", "ci_lower"), ("high", "ci_upper")):
            C.near(f"{case} {a}", f[a], r[b], ALGEBRA)
        C.near(f"{case} ln p", f["log10p"][0] * math.log(10), r["ln_p"])
        if which == "primary":
            C.same(f"{case} included", [x["label"] for x in c["studies"] if x["state"] == "included"], r["included"])
    C.record(check, "X180.mh.estimates", 36)


def _sparse(S, check) -> None:
    C = _Compare()
    for m in ("RR", "OR"):
        c = S.run("Z01", m)
        C.same(f"{m} paused", (c["state"], c["refusal"]["id"]), ("refused", "meta.sparse.pause"))
        ds = S.data("Z01")
        before = ds.raw.copy(deep=True)
        c = S.run("Z01", m, ds=ds, sparse="add_half")
        r = S.ref["pools"][f"Z01|{m}|half|REML"]
        _main(C, f"Z01 {m} half", c, r)
        C.same(f"{m} corrected", [x["label"] for x in c["studies"] if x["corrected"]], r["corrected"])
        C.same(f"{m} labelled", any("0.5 was added" in w for w in _warnings(c)), True)
        C.same(f"{m} counts unchanged", bool(before.equals(ds.raw)), True)
    C.record(check, "X180.sparse.pause", 40)


def _warnings(c) -> list[str]:
    from ..analysis.meta import report

    return report.warnings_of(c)


class _RStarted(Exception):
    pass


def _refused(S, check) -> None:
    from ..analysis.meta import engine

    class NoR:
        started = 0

        def run(self, *_a, **_k):
            NoR.started += 1
            raise _RStarted
    want, got = {}, {}
    for name, m, cols, rid in REFUSED:
        ds = S.data(name)
        before = ds.raw.copy(deep=True)
        want[f"{name} {m}"] = ["refused", rid, True]
        try:
            res, _ = engine.fit(NoR(), ds, define(m, cols))
        except _RStarted:
            got[f"{name} {m}"] = ["R started", None, bool(before.equals(ds.raw))]
            continue
        c = res.values["meta"]
        got[f"{name} {m}"] = [c["state"], (c.get("refusal") or {}).get("id"), bool(before.equals(ds.raw)) and not res.tables]
    bad = {k: (got[k], want[k]) for k in want if got[k] != want[k]}
    check("X180.edge.refused", NAME["X180.edge.refused"], {"cases": len(REFUSED), "different": {}, "r_started": 0},
          {"cases": len(got), "different": bad, "r_started": NoR.started}, evidence="; ".join(f"{k}: {v[1]}" for k, v in got.items()))


def _zero_variance(S, check) -> None:
    want, got = {}, {}
    for name, m in (("Z02", "RD"), ("Z03", "RR"), ("Z03", "RD")):
        c = S.run(name, m)
        d = S.run(name, m, zero_variance_excluded=True)
        out = [x["label"] for x in d["studies"] if x["state"] != "included"]
        want[f"{name} {m}"] = ["meta.sparse.zero_variance", "fitted", 11, ["Ward-01"]]
        got[f"{name} {m}"] = [(c["refusal"] or {}).get("id"), d["state"], d["counts"]["k"], out]
    check("X180.edge.zero_variance", NAME["X180.edge.zero_variance"], want, got, kind="app+R")


def _single(S, check) -> None:
    c, r, C = S.run("Z22", "GEN"), S.ref["effects"]["Z22|GEN|none"][0], _Compare()
    C.same("state", c["state"], "single")
    C.same("no pooled output", [c["main"], c["prediction"], bool(c["compare"]), bool(c["leave_one_out"]), bool(c["egger"])], [None, None, False, False, False])
    C.near("low", c["single"]["low"], r["ci_lower"], ALGEBRA), C.near("high", c["single"]["high"], r["ci_upper"], ALGEBRA)
    C.record(check, "X180.edge.single_study", 4)


def _reversed(S, check) -> None:
    C = _Compare()
    for m in ("RR", "OR", "RD"):
        a, b = S.run("restraints", m)["main"], S.run("Z24", m)["main"]
        _main(C, f"Z24 {m}", S.run("Z24", m), S.ref["pools"][f"Z24|{m}|none|REML"])
        C.near(f"{m} sign", b["estimate"], -a["estimate"]), C.near(f"{m} low", b["low"], -a["high"]), C.near(f"{m} high", b["high"], -a["low"])
        C.near(f"{m} tau2", b["tau2"], a["tau2"]), C.near(f"{m} Q", b["Q"], a["Q"])
        if m != "RD":
            C.near(f"{m} reciprocal", b["estimate_shown"] * a["estimate_shown"], 1.0)
    C.record(check, "X180.edge.reversed", 60)


def _moderators(S, check) -> None:
    C = _Compare()
    for case, (name, m, col) in {"generic": ("generic", "GEN", "moderator"), "restraints RR by setting": ("restraints", "RR", "setting"),
                                 "three groups": ("FX180-three_groups", "GEN", "group")}.items():
        r, slope = S.ref["moderators"][case], col == "moderator"
        c = S.run(name, m, {"moderator": col}, moderator_type="continuous" if slope else "subgroup")
        g = c["regression"]
        C.near(f"{case} tau2", g["tau2"], r["tau2"]), C.near(f"{case} QE", g["Q"], r["QE"])
        for i in range(len(g["b"])):
            x = r["coefficients"]["intercept" if i == 0 else "slope" if slope else c["moderator"]["groups"][i]]
            for a, b in (("b", "estimate"), ("se", "se"), ("lb", "ci_lower"), ("ub", "ci_upper"), ("p", "p")):
                C.near(f"{case} coefficient {i} {a}", g[a][i], x[b])
        o = r["omnibus"]
        C.near(f"{case} F", g["omnibus"]["stat"], o["F"]), C.near(f"{case} p", g["omnibus"]["p"], o["p"])
        C.same(f"{case} df", (g["omnibus"]["df1"], g["omnibus"]["df2"]), (o["df1"], o["df2"]))
    c = S.run("FX180-group_of_one", "GEN", {"moderator": "group"}, moderator_type="subgroup")
    C.same("group of one study", (c["state"], c["regression"], bool(c["moderator"]["withheld"])), ("fitted", None, True))
    C.record(check, "X180.moderators", 45)


def _withheld(S, check) -> None:
    egger = {"egger": True, "generic_mean_difference": True}
    a = S.run("Z16", "GEN", {"moderator": "moderator"}, moderator_type="continuous")
    b, c, C = S.run("Z17", "GEN", **egger), S.run("Z18", "GEN", **egger), _Compare()
    C.same("Z16 constant moderator", (a["state"], a["regression"], bool(a["moderator"]["withheld"])), ("fitted", None, True))
    C.same("Z17 nine studies", b["egger"]["withheld"]["id"], "meta.egger.few"), C.same("Z18 equal precision", c["egger"]["withheld"]["id"], "meta.egger.precision")
    C.same("pooled results still run", [(x["state"], x["counts"]["k"], "estimate" in x["main"]) for x in (b, c)], [("fitted", 9, True), ("fitted", 12, True)])
    C.record(check, "X180.withheld_tests", 4)


def _loo(S, check) -> None:
    C, r = _Compare(), S.ref["leave_one_out"]["restraints|RR|REML"]
    fits = S.run("restraints", "RR", leave_one_out=True)["leave_one_out"]["fits"]
    C.same("order", [x["label"] for x in fits], list(r))
    for x in fits:
        q = r[x["label"]]
        C.near(f"without {x['label']}", x["fit"]["estimate"], q["estimate"]), C.near(f"without {x['label']} tau2", x["fit"]["tau2"], q["tau2"])
        C.near(f"without {x['label']} low", x["fit"]["low"], q["modified_kh"]["ci_lower"])
        C.near(f"without {x['label']} high", x["fit"]["high"], q["modified_kh"]["ci_upper"])
    C.record(check, "X180.leave_one_out", 49)


def _egger(S, check) -> None:
    C = _Compare()
    for case, (name, m, kw) in {"generic": ("generic", "GEN", {"generic_mean_difference": True}), "raw mean differences, 12 studies": ("FX180-md12", "MD", {})}.items():
        g, r = S.run(name, m, egger=True, **kw)["egger"], S.ref["egger"][case]
        for got, k in ((g["b"][0], "intercept"), (g["b"][1], "slope"), (g["se"][0], "intercept_se"), (g["p"][0], "p"), (g["lb"][0], "ci_lower"), (g["ub"][0], "ci_upper")):
            C.near(f"{case} {k}", got, r[k])
    C.same("Hedges g", S.run("FX180-md12", "SMD", egger=True)["egger"]["withheld"]["id"], "meta.egger.measure")
    C.record(check, "X180.egger", 13)


def _numbers(c: dict) -> list:
    return [c["main"][k] for k in ("estimate", "se_used", "low", "high", "tau2", "Q")]


def _recovers(S, check) -> None:
    from ..analysis.meta import engine

    first, code = S.run("restraints", "RR"), engine.R_FUNCTIONS
    changed = code.replace("maxiter = 2000", "maxiter = 1")
    try:
        engine.R_FUNCTIONS = changed
        failed = S.run("restraints", "RR")
    finally:
        engine.R_FUNCTIONS = code
    again = S.run("restraints", "RR")
    check("X180.failure.recovers", NAME["X180.failure.recovers"],
          {"limit_changed": True, "state": "withheld", "id": "meta.fit.failed", "estimate_present": False, "next": _numbers(first)},
          {"limit_changed": changed != code, "state": failed["state"], "id": (failed["refusal"] or {}).get("id"),
           "estimate_present": "estimate" in (failed["main"] or {}), "next": _numbers(again)}, kind="app+R")


def _script(S, check) -> None:
    from ..analysis.meta import engine
    from ..rbridge.locate import r_library_extras

    res = engine.fit(S.sess, S.data("restraints"), define("RR"))[0]
    d = S.ctx.dir("script")
    extra = ", ".join(json.dumps(str(p).replace("\\", "/")) for p in r_library_extras())
    head = f".libPaths(c(.libPaths(), {extra}))\n" if extra else ""             # source run: the additions are separate folders
    (d / "replay.R").write_text(head + res.script + '\ncat("\\n", sprintf("%.17g", c(sx_result$main$b, sx_result$main$se, sx_result$main$tau2)))\n', encoding="utf-8")
    r = S.ctx.run_r(d, "replay.R", timeout=300)
    m = res.values["meta"]["main"]
    try:
        got = [float(x) for x in r.stdout.split()[-3:]]
    except ValueError:
        got = r.stdout[-200:]
    check("X180.script.replays", NAME["X180.script.replays"], [m["estimate"], m["se_used"], m["tau2"]], got, ok=r.returncode == 0 and got == [m["estimate"], m["se_used"], m["tau2"]],
          kind="script-R", evidence=f"exit {r.returncode}")


def _project(S, check) -> None:
    from ..analysis.meta import engine
    from ..analysis.meta.state import MetaSlot, result_status
    from ..core.project import Project
    from .integrity import sha256_file

    d, ds, syn = S.ctx.dir("project"), S.data("restraints"), define("RR")
    p, path = Project(ds), d / "study.sxp"
    p.save(path)
    older, formats = sha256_file(path), [Project.open(path).loaded_version]
    p = Project.open(path)
    res, art = engine.fit(S.sess, p.dataset, syn)
    p.add_result(res, art)
    slot = p.meta.add(MetaSlot(syn, "Main"))
    recorded = slot.record_fit(res, p.dataset)
    p.save(path)
    q = Project.open(path)
    s, r = q.meta.slots[0], q.results[0]
    formats.append(q.loaded_version)
    states = [result_status(r, q.meta, q.dataset).current]
    s.set(s.synthesis.with_(level=0.9))
    states.append(result_status(r, q.meta, q.dataset).current)
    s.undo()
    states.append(result_status(r, q.meta, q.dataset).current)
    check("X180.project.format6", NAME["X180.project.format6"],
          {"recorded": True, "formats": [2, 6], "backup_is_the_older_file": True, "same_numbers": True, "current": [True, False, True]},
          {"recorded": recorded, "formats": formats, "backup_is_the_older_file": p.backup_path is not None and sha256_file(p.backup_path) == older,
           "same_numbers": _numbers(r.values["meta"]) == _numbers(res.values["meta"]), "current": states}, kind="app+R")


STEPS = [
    ("X180.inputs.pinned", "embedded inputs and independent references equal their SHA-256", _inputs),
    ("X180.packages.bundled", "the five pinned R packages load from the program's own libraries only", _packages),
    ("X180.effects.direct", "study effects and variances of five measures", _effects),
    ("X180.pool.random", "random effects (REML, modified Knapp-Hartung) with prediction interval and weights", _random),
    ("X180.pool.comparisons", "DL, plain Knapp-Hartung, normal limits and common effect beside the main result", _comparisons),
    ("X180.pool.few_studies", "two, four and five studies; identical effects", _few),
    ("X180.pool.tail", "a very small p value keeps its logarithm", _tail),
    ("X180.mh.estimates", "Mantel-Haenszel RR and OR with the rule for studies with events in every patient", _mh),
    ("X180.sparse.pause", "a zero cell pauses; the 0.5 sensitivity is labelled, counts unchanged", _sparse),
    ("X180.edge.refused", "impossible, dependent and incompatible studies refused by id before R starts", _refused),
    ("X180.edge.zero_variance", "zero variance: pause, then only the named study is left out", _zero_variance),
    ("X180.edge.single_study", "one study: its own result, no pooled output", _single),
    ("X180.edge.reversed", "reversed comparison: reciprocal ratios, same heterogeneity", _reversed),
    ("X180.moderators", "regression and subgroup tests; no test with a group of one study", _moderators),
    ("X180.withheld_tests", "tests withheld by id while the pooled result still runs", _withheld),
    ("X180.leave_one_out", "twelve refits, each study left out once", _loo),
    ("X180.egger", "regression test for mean differences, withheld for Hedges g", _egger),
    ("X180.failure.recovers", "no numbers after a fit that did not converge; the next fit is identical", _recovers),
    ("X180.script.replays", "the complete R script gives the same digits in a new R session", _script),
    ("X180.project.format6", "project format 6: save, reopen, out of date and current again, backup", _project),
]
NAME = {c: n for c, n, _f in STEPS}
CHECK_IDS = {"X180": [c for c, _n, _f in STEPS]}


def case_x180(ctx) -> None:
    S = _Meta(ctx)
    try:
        for cid, name, fn in STEPS:
            _guarded(ctx, [(cid, name)], lambda check, fn=fn: fn(S, check))
    finally:
        S.stop()


CASES = [("X180", case_x180)]
