"""Entry point: `python -m statexplore [file.sxp | dataset]`."""
from __future__ import annotations

import logging
import sys
from pathlib import Path


def selftest() -> int:
    """Headless check used after packaging: R is found, the worker runs, psych works."""
    import tempfile

    import pandas as pd

    from .analysis import eda
    from .analysis.session import RSession
    from .core.importers import import_file
    from .rbridge.locate import find_rscript, r_library
    from .rbridge.worker import RWorker

    lines: list[str] = []

    def say(text: str) -> None:  # the windowed (frozen) build has no console: also write a report file
        lines.append(text)
        print(text)
        Path(tempfile.gettempdir(), "statexplore_selftest.txt").write_text("\n".join(lines), encoding="utf-8")

    rscript = find_rscript()
    say(f"Rscript: {rscript}\nR library: {r_library()}")
    if rscript is None:
        say("FAIL: R not found")
        return 2
    tmp = Path(tempfile.mkdtemp())
    pd.DataFrame({"x": [1.0, 2, 3, 4, 5], "y": [2.0, 1, 4, 3, 6]}).to_csv(tmp / "d.csv", index=False)
    ds = import_file(tmp / "d.csv")
    with RWorker(rscript) as w:
        res = eda.describe(RSession(w, tmp / "s"), ds, ["x", "y"])
    mean = res.tables[0].rows[0][1] if res.tables else None
    say(f"engine: {res.engine.version}; packages: {res.engine.packages}; mean(x) = {mean}")
    ok = res.status.value == "ok" and mean == 3.0
    if ok and "--full" in sys.argv:
        ok = _full_selftest(say, rscript, tmp)
    say("OK" if ok else f"FAIL: {res.messages}")
    import shutil

    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if ok else 1


def _full_selftest(say, rscript, tmp: Path) -> bool:
    """One real analysis per workspace + exports, to prove every bundled R package loads."""
    import os

    import numpy as np
    import pandas as pd

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from .analysis import comparison, mixed, survey, teaching, validation
    from .analysis.measurement import VariableTreatment
    from .analysis.builders import BY_KEY
    from .analysis.framework import run_analysis
    from .analysis.models import ModelSpec
    from .analysis.session import RSession
    from .core.importers import import_file
    from .core.project import Project
    from .discovery.engine import create_run, execute
    from .discovery.space import SearchSettings
    from .export.exporters import export
    from .rbridge.worker import RWorker

    app = QApplication.instance() or QApplication([])  # needed for PDF export
    assert app is not None
    rng = np.random.default_rng(1)
    n = 120
    df = pd.DataFrame({"id": np.repeat(np.arange(1, 41), 3), "t": np.tile([0, 1, 2], 40),
                       "x": rng.normal(size=n), "g": rng.choice(["a", "b"], n)})
    df["y"] = df["x"] * (df["g"] == "b") + 0.3 * df["t"] + np.repeat(rng.normal(0, 1, 40), 3) + rng.normal(size=n)
    df["yb"] = (df["y"] > df["y"].median()).astype(int)
    df["lik"] = np.clip(np.round(2.5 + df["y"]), 1, 5)
    mu = np.exp(0.8 + 0.3 * df["x"])                          # alpha.3 overdispersed counts (Poisson / NB2)
    df["cnt"] = rng.negative_binomial(2, 2 / (2 + mu))
    df.to_csv(tmp / "full.csv", index=False)
    ds = import_file(tmp / "full.csv")
    ds.set_variable_field("lik", "measure", "ordinal")
    ds.set_variable_field("yb", "measure", "nominal")
    ds.set_variable_field("cnt", "measure", "continuous")
    proj = Project(ds)
    ok = True
    with RWorker(rscript) as w:
        sess = RSession(w, tmp / "full")

        def po_check():
            # v1.3.1 STAT-15: the proportional-odds table holds real tests (v1.3.0 showed only dashes)
            res, art = run_analysis(sess, ds, BY_KEY["ordinal_reg"], {"dependent": ["lik"], "predictors": ["x", "g"]}, {})
            po = next(t for t in res.tables if t.name.startswith("Proportional-odds"))
            st, p = po.columns.index("status"), po.columns.index("p")
            if not any(r[st] == "tested" and r[p] is not None for r in po.rows):
                raise AssertionError(f"no proportional-odds test was estimable: {po.rows}")
            return res, art

        checks = [
            ("proportional-odds check", po_check),
            ("linear regression", lambda: run_analysis(sess, ds, BY_KEY["lm"], {"dependent": ["y"], "predictors": ["x", "g"]},
                                                       {"interactions": "two_way"})),
            ("logistic regression", lambda: run_analysis(sess, ds, BY_KEY["logistic"], {"dependent": ["yb"], "predictors": ["x"]}, {})),
            ("factorial ANOVA", lambda: run_analysis(sess, ds, BY_KEY["anova_oneway"], {"dependent": ["y"], "factors": ["g"]}, {})),
            ("mediation", lambda: run_analysis(sess, ds, BY_KEY["mediation"], {"x": ["x"], "mediator": ["t"], "dependent": ["y"]},
                                               {"boot": 200})),
            ("Teaching Studio", lambda: teaching.run(sess, ds, ModelSpec("y", [("x", "g")], "gaussian"),
                                                     teaching.PlotSpec(x="x", group="g"))),
            ("comparison", lambda: comparison.compare(sess, ds, [ModelSpec("y", [("x",)], "gaussian"),
                                                                ModelSpec("y", [("x", "g")], "gaussian")])),
            ("mixed (lme4)", lambda: mixed.run(sess, ds, mixed.MixedSpec(outcome="y", id="id", time="t", predictors=["g"]))),
            ("mixed (nlme AR1)", lambda: mixed.run(sess, ds, mixed.MixedSpec(outcome="y", id="id", time="t", residual="ar1"))),
            ("mixed (mmrm)", lambda: mixed.run(sess, ds, mixed.MixedSpec(outcome="y", id="id", time="t", time_type="categorical",
                                                                         random="none", residual="unstructured"))),
            ("cross-validation", lambda: validation.cross_validate(sess, ds, ModelSpec("y", [("x",)], "gaussian"), "kfold", 4)),
            # v1.1
            ("2x2 association", lambda: run_analysis(sess, ds, BY_KEY["assoc_2x2"], {"outcome": ["yb"], "group": ["g"]},
                                                     {"event": 1.0, "outcome_ref": 0.0, "exposed": "b", "comparison": "a"})),
            ("ordinal regression", lambda: run_analysis(sess, ds, BY_KEY["ordinal_reg"], {"dependent": ["lik"], "predictors": ["x"]}, {})),
            ("multinomial regression", lambda: run_analysis(sess, ds, BY_KEY["multinom_reg"], {"dependent": ["lik"], "predictors": ["x"]}, {})),
            ("continuous treatment", lambda: run_analysis(sess, ds, BY_KEY["lm"], {"dependent": ["lik"], "predictors": ["x"]}, {},
                                                          treatments=[VariableTreatment("lik", "continuous", acknowledged=True)])),
            ("binary mixed (glmer)", lambda: mixed.run(sess, ds, mixed.MixedSpec(outcome="yb", id="id", time="t", family="binomial"))),
            ("ordinal mixed (clmm)", lambda: mixed.run(sess, ds, mixed.MixedSpec(outcome="lik", id="id", time="t", family="ordinal"))),
            ("GEE (geepack)", lambda: mixed.run(sess, ds, mixed.MixedSpec(outcome="yb", id="id", time="t", family="binomial",
                                                                          estimator="gee", random="none"))),
            ("survey (svymean)", lambda: survey.run(sess, ds, survey.SurveyDesign(psu="id", pooled_waves_ack=True), "mean", ["y"])),
            # alpha.3 (W1): new ordinary analyses; MASS (NB2) and the base-R robust / bootstrap code paths
            ("Poisson regression", lambda: run_analysis(sess, ds, BY_KEY["glm_poisson"], {"dependent": ["cnt"], "predictors": ["x"]}, {})),
            ("NB2 regression (MASS)", lambda: run_analysis(sess, ds, BY_KEY["glm_nb2"], {"dependent": ["cnt"], "predictors": ["x"]}, {})),
            ("robust (HC3) regression", lambda: run_analysis(sess, ds, BY_KEY["lm_robust"], {"dependent": ["y"], "predictors": ["x", "g"]}, {})),
            ("bootstrap CI", lambda: run_analysis(sess, ds, BY_KEY["boot_mean"], {"dependent": ["y"]}, {"boot_draws": 1000})),
            ("Mann-Whitney", lambda: run_analysis(sess, ds, BY_KEY["mann_whitney"], {"dependent": ["y"], "group": ["g"]}, {})),
            ("equivalence (TOST)", lambda: run_analysis(sess, ds, BY_KEY["equivalence_tost"], {"dependent": ["y"]},
                                                        {"lower": -1.0, "upper": 1.0})),
        ]
        for name, fn in checks:
            try:
                res, art = fn()
                good = res.status.value in ("ok", "warning")
                say(f"  {'ok ' if good else 'BAD'} {name}: {res.status.value} {res.messages[:1] if not good else ''}")
                ok &= good
                proj.add_result(res, art)
            except Exception as e:  # report and continue
                say(f"  BAD {name}: {e}")
                ok = False
    try:   # v1.7.0 (OWN-170-05): the CFA/SEM engine (lavaan, r/library_v170 merged into rlib) and semTools load
        from .analysis.sem import engine as sem_engine
        from .analysis.sem import parse as sem_parse

        f = rng.normal(size=(200, 2)) @ np.array([[1.0, 0.0], [0.4, 0.9]])
        cf = pd.DataFrame({f"i{j + 1}": 0.8 * f[:, j // 3] + 0.6 * rng.normal(size=200) for j in range(6)})
        cf.to_csv(tmp / "cfa.csv", index=False)
        cds = import_file(tmp / "cfa.csv")
        with RWorker(rscript) as w3:
            s3 = RSession(w3, tmp / "cfa")
            res, _ = sem_engine.fit(s3, cds, sem_parse("F1 =~ i1 + i2 + i3\nF2 =~ i4 + i5 + i6"))
            st = w3.run("sx_result <- list(v = as.character(utils::packageVersion('semTools')))",
                        packages=["semTools"], isolate=True).result
        c = res.values.get("sem") or {}
        good = res.status.value in ("ok", "warning") and (c.get("convergence") or {}).get("converged") is True \
            and (c.get("engine") or {}).get("lavaan") == "0.7.4" and st.get("v") == "0.5.10"
        say(f"  {'ok ' if good else 'BAD'} CFA (lavaan {(c.get('engine') or {}).get('lavaan')}, semTools {st.get('v')}): "
            f"{res.status.value} {res.messages[:1] if not good else ''}")
        ok &= good
    except Exception as e:  # noqa: BLE001
        say(f"  BAD CFA (lavaan): {e}")
        ok = False
    try:   # v1.8.0 (OWN-180-05): metafor (r/library_v180 merged into rlib) loads and fits a REML model
        # equal sampling variances v have the closed form mu = mean(y) = 0.45, tau2 = var(y) - v = 0.35 / 3 - 0.01
        with RWorker(rscript) as w4:
            m = w4.run("f <- metafor::rma.uni(yi = c(0.1, 0.3, 0.5, 0.9), vi = rep(0.01, 4), method = 'REML')\n"
                       "sx_result <- list(v = as.character(utils::packageVersion('metafor')), mu = as.numeric(f$beta),"
                       " tau2 = f$tau2)", packages=["metafor"], isolate=True).result
        good = m["v"] == "5.2.1" and abs(m["mu"] - 0.45) < 1e-8 and abs(m["tau2"] - (0.35 / 3 - 0.01)) < 1e-6
        say(f"  {'ok ' if good else 'BAD'} meta-analysis (metafor {m['v']}): mu = {m['mu']:.6f}, tau2 = {m['tau2']:.6f}")
        ok &= good
    except Exception as e:  # noqa: BLE001
        say(f"  BAD meta-analysis (metafor): {e}")
        ok = False
    try:   # v1.9.0 (OWN-190-03): pscl (r/library_v190 merged into rlib) loads and fits a zero-inflated Poisson model
        # without predictors the estimate has a closed form: mu / (1 - exp(-mu)) = mean of the positive counts
        with RWorker(rscript) as w5:
            m = w5.run("y <- c(0, 0, 0, 0, 0, 1, 2, 3, 4, 5)\n"
                       "f <- pscl::zeroinfl(y ~ 1 | 1, control = pscl::zeroinfl.control(reltol = 1e-16))\n"
                       "mu <- uniroot(function(m) m / (1 - exp(-m)) - 3, c(0.1, 10), tol = 1e-12)$root\n"
                       "sx_result <- list(v = as.character(utils::packageVersion('pscl')), mu = exp(f$coefficients$count[[1]]), want = mu)",
                       packages=["pscl"], isolate=True).result
        good = m["v"] == "1.5.9" and abs(m["mu"] - m["want"]) < 1e-5
        say(f"  {'ok ' if good else 'BAD'} zero-inflated counts (pscl {m['v']}): mu = {m['mu']:.6f}")
        ok &= good
    except Exception as e:  # noqa: BLE001
        say(f"  BAD zero-inflated counts (pscl): {e}")
        ok = False
    try:   # v1.7.0 acceptance P1: the SEM path diagram (matplotlib Figure + svg / pdf / agg backends) in the build
        from .viz import sem_diagram as SD

        sizes = {fmt: len(SD.render(c, fmt)) for fmt in ("svg", "pdf", "png")}
        heads = {fmt: SD.render(c, fmt)[:8] for fmt in ("svg", "pdf", "png")}
        good = all(sizes.values()) and heads["pdf"].startswith(b"%PDF") and heads["png"].startswith(b"\x89PNG") \
            and (b"<?xml" in heads["svg"] or heads["svg"].startswith(b"<svg"))
        say(f"  {'ok ' if good else 'BAD'} SEM diagram (svg / pdf / png): {sizes}")
        ok &= good
    except Exception as e:  # noqa: BLE001
        say(f"  BAD SEM diagram: {e!r}")
        ok = False
    try:   # alpha.3 Research Design engine: SciPy noncentral distributions must be in the frozen build
        from .design.power import DesignSpec, solve_n

        ss = solve_n(DesignSpec("two_t", 0.4, ratio=1.5, attrition=0.15))
        good = (ss.min_n, ss.counts["recruited"]) == (83, 246)
        say(f"  {'ok ' if good else 'BAD'} research design: n1 = {ss.min_n}, recruited = {ss.counts['recruited']}")
        ok &= good
    except Exception as e:  # noqa: BLE001
        say(f"  BAD research design: {e}")
        ok = False
    try:
        run = execute(create_run(ds, SearchSettings(outcome="y", candidates=["x", "g", "t"], workers=1,
                                                    max_models=None, max_minutes=None)), ds, rscript=str(rscript))
        say(f"  {'ok ' if run.status == 'complete' else 'BAD'} discovery: {run.status}")
        ok &= run.status == "complete"
        proj.searches.append(run)
        # v1.2: interaction combinations, longitudinal structures (nlme / mmrm / GEE), structure comparison
        for label, st in [("discovery (combinations)", SearchSettings(outcome="y", candidates=["x", "g"],
                                                                      strategy="combinations", include_main=True)),
                          ("discovery (longitudinal nlme AR1)", SearchSettings(
                              outcome="y", candidates=["x"], participant="id", time="t", strategy="time", structure="ar1")),
                          ("discovery (GEE)", SearchSettings(outcome="yb", candidates=["x"], family="binomial",
                                                             participant="id", time="t", strategy="time",
                                                             structure="gee_exch")),
                          ("discovery (structure comparison)", SearchSettings(
                              outcome="y", candidates=["x"], required=["t"], participant="id", time="t",
                              workflow="structure", structures=["ri", "rs", "mmrm_cs"]))]:
            st.workers, st.max_models, st.max_minutes = 1, None, None
            st.family = st.family or "gaussian"
            r2 = execute(create_run(ds, st), ds, rscript=str(rscript))
            good = r2.status == "complete" and all(r["status"] in ("ok", "warning") for r in r2.rows)
            say(f"  {'ok ' if good else 'BAD'} {label}: {r2.status}"
                + ("" if good else f" {[r['reason'] for r in r2.rows if r['status'] not in ('ok', 'warning')][:1]}"))
            ok &= good
        # v1.3.2: participants nested in clusters (shared structure builder, identity-verified transfer)
        cl = pd.DataFrame({"school": np.repeat(np.arange(1, 13), 24), "pid": np.repeat(np.arange(1, 73), 4),
                           "w": np.tile([0, 1, 2, 3], 72)})
        cl["grp"] = (cl["pid"] % 2).astype(int)
        cl["y"] = (10 + 0.5 * cl["w"] + 0.6 * cl["grp"] + np.repeat(rng.normal(0, 2, 12), 24)
                   + np.repeat(rng.normal(0, 1, 72), 4) + np.repeat(rng.normal(0, .3, 72), 4) * cl["w"]
                   + rng.normal(size=len(cl)))
        cl.to_csv(tmp / "clustered.csv", index=False)
        cds = import_file(tmp / "clustered.csv")
        cds.set_variable_field("grp", "measure", "nominal")
        with RWorker(rscript) as w2:
            s2 = RSession(w2, tmp / "clustered")
            res, _ = mixed.run(s2, cds, mixed.MixedSpec(outcome="y", id="pid", time="w", predictors=["grp"],
                                                        cluster="school", random="slope", residual="ar1",
                                                        interactions="none"))
            fit = next(t for t in res.tables if t.name == "Model fit")
            good = res.status.value in ("ok", "warning") and fit.rows[0][fit.columns.index("clusters")] == 12
            say(f"  {'ok ' if good else 'BAD'} mixed (clustered RS + AR1): {res.status.value}")
            ok &= good
            b = execute(create_run(cds, SearchSettings(outcome="y", family="gaussian", candidates=["grp"],
                                                       required=["w"], participant="pid", time="w", cluster="school",
                                                       workflow="structure", structures=["ri", "rs_ar1", "car1"],
                                                       workers=1, max_models=None, max_minutes=None)),
                        cds, rscript=str(rscript))
            good = b.status == "complete" and all(r["status"] in ("ok", "warning") for r in b.rows)
            say(f"  {'ok ' if good else 'BAD'} discovery (clustered workflow B): {b.status}")
            ok &= good
            row = next(r for r in b.rows if r["structure"] == "rs_ar1")
            tr, _ = mixed.run(s2, cds, mixed.spec_from_discovery(b, row))
            good = tr.values.get("identity_check") == "verified"
            say(f"  {'ok ' if good else 'BAD'} transfer identity (fingerprints): {tr.values.get('identity_check')}")
            ok &= good
        # EXT-A5-06: record the measured destination lengths (a destination too long for this Windows is refused
        # by the export itself with the lengths and the usable folder length, before anything is written)
        from .export.bundle import path_limit

        dest = tmp / "export"
        say(f"  export destination: {len(str(dest.resolve()))} characters; path limit: "
            f"{path_limit() or 'none (long paths enabled or not Windows)'}")
        out = export(proj, [r.id for r in proj.results], dest, {"xlsx", "docx", "pdf", "R", "py"},
                     [run.id])
        say(f"  ok  exports: {len(out)} files; longest full path {max(len(str(p)) for p in out)} characters")
        proj.save(tmp / "p.sxp")
        Project.open(tmp / "p.sxp")
        say("  ok  project save/reopen")
        from .rbridge.console import RConsole

        con = RConsole(tmp / "console", rscript=str(rscript))
        con.set_dataset(ds)
        cres = con.run("m <- mean(my_data$y)\nplot(my_data$x, my_data$y)\nm")
        good = not cres.error and len(cres.plots) == 1
        say(f"  {'ok ' if good else 'BAD'} R console (separate process, plot captured)")
        ok &= good
    except Exception as e:
        say(f"  BAD discovery/export/project: {e}")
        ok = False
    return ok


def main() -> int:
    from .core.profile import take_profile_argument

    try:      # alpha.6: `--profile <dir>` isolates settings, recovery, snapshots, user library and log
        sys.argv[1:] = take_profile_argument(sys.argv[1:])
    except ValueError as e:
        if sys.stderr is not None:          # windowed build: no stderr (lessons)
            print(f"StatExplore: {e}", file=sys.stderr)
        return 2
    if len(sys.argv) > 1 and sys.argv[1] == "--ata-pilot":
        from .ata_pilot import main as ata_main

        return ata_main(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "--ata-pilot-x19":   # v1.5.0 QA seam: ATA-216 ... ATA-219 (adapter 0.10.0)
        from .ata_pilot_x19 import main as ata_x19_main

        return ata_x19_main(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "--ata-pilot-x20":   # v1.6.0 QA seam: ATA-220 ... ATA-224 (adapter 0.11.0)
        from .ata_pilot_x20 import main as ata_x20_main

        return ata_x20_main(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "--ata-pilot-x21":   # v1.7.0 QA seam: ATA-228 ... ATA-233 CFA / SEM (adapter 0.12.0)
        from .ata_pilot_x21 import main as ata_x21_main

        return ata_x21_main(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "--ata-gui":    # QA seam (W0 A3): one pilot case through the real pages
        from .ata_gui import main as ata_gui_main

        return ata_gui_main(sys.argv[2:])
    if "--selftest" in sys.argv:
        return selftest()
    if "--acceptance" in sys.argv:          # v1.3.6: consolidated automated acceptance run (tests 55-61)
        from .acceptance import main as acceptance_main

        return acceptance_main(sys.argv)
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from .gui.main_window import MainWindow

    from .core.profile import profile_dir

    log_dir = profile_dir() or Path.home() / "AppData" / "Local" / "StatExplore"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=log_dir / "statexplore.log", level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    app = QApplication(sys.argv)
    app.setApplicationName("StatExplore")
    # v1.8.0 44D: every color of the program is chosen for a light page. With a dark Windows 11 theme Qt would put the
    # same dark titles and status texts on a dark page (1.1:1). Windows high contrast is not affected by this.
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    from .gui import gui_gc

    gui_gc.install(app)                     # before any page: no garbage collection on a background thread
    win = MainWindow()
    win.show_fitted()
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg.lower().endswith(".sxp"):
            win.open_project(arg)
        else:
            win.import_path(arg)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
