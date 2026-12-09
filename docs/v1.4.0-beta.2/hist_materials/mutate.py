"""Re-anchor historical surviving mutants on the current source; run the killing test selection; record outcome."""
import shutil, subprocess, sys
from pathlib import Path
SRC = Path("/mnt/e/sx_b2_hist/src")
BASE = Path("/mnt/e/sx_b2_work/hist/mut")
M = {
 "M07_no_stale_temp_cleaning": ("statexplore/core/persistence.py", "            if t.is_file() and time.time() - t.stat().st_mtime > hours * 3600:\n                t.unlink(missing_ok=True)", "            pass", "tests\\test_b2_hist.py", "aud4b_12b"),
 "M14_weak_theta_never_shown": ("statexplore/analysis/glm.py", "if (sx_weak_theta) sx_checks <- c(", "if (FALSE) sx_checks <- c(", "tests\\test_b2_hist.py", "aud4a_07"),
 "M20_theta_limit_never_shown": ("statexplore/analysis/glm.py", "if (isTRUE(sx_nb_limit)) sx_checks <- c(", "if (FALSE) sx_checks <- c(", "tests\\test_b2_hist.py", "aud4a_07"),
 "N12_poisson_limit_always": ("statexplore/analysis/glm.py", "if (sx_fit$theta > 100) \\\" (the data", "if (TRUE) \\\" (the data", "tests\\test_b2_hist.py", "aud4a_07"),
 "M19_illc_hint_never": ("statexplore/analysis/glm.py", "kappa(sx_fit$qr) > 1e12", "FALSE", "tests\\test_b2_hist.py", "aud5_07"),
 "M19b_illc_hint_always": ("statexplore/analysis/glm.py", "kappa(sx_fit$qr) > 1e12", "TRUE", "tests\\test_b2_hist.py", "aud5_07"),
 "N11_count_in_message": ("statexplore/analysis/glm.py", "the predictors separate some zero counts from the rest", "the predictors separate 30 zero count(s) from the rest", "tests\\test_b2_hist.py", "aud6_04"),
 "B1_unavailable_keeps_ci_low": ("statexplore/core/typed_adapters.py", "limits != ((True, True) if status == \"ok\" else (False, False))", "(limits != (True, True) if status == \"ok\" else limits[1])", "tests\\test_b2_hist.py", "aud23_03"),
 "P3_invalid_cond_max_falls_back": ("statexplore/analysis/plots.py", "            bad.append(f\"the stored band-withholding threshold {stored!r} is not one this program uses (1e8, \"\n                       f\"{WALD_COND_MAX:g})\")\n            return True", "            fit_max = 1e8", "tests\\test_b2_hist.py", "aud23_03"),
 "N05_gamma_exposure_guard": ("statexplore/analysis/glm.py", "if key == \"glm_gamma\" and vars_.get(\"exposure\"):", "if False:", "tests\\test_b2_hist.py", "gamma_sample_policy"),
 "N06_non_integer_guard": ("statexplore/analysis/glm.py", " || any(sx_y != round(sx_y))) stop(", ") stop(", "tests\\test_b2_hist.py", "whole_numbers"),
 "N07_no_lp_time_limit": ("statexplore/analysis/glm.py", "options={\"time_limit\": 20.0}", "options={}", "tests\\test_b2_hist_partial.py", "aud7_n07"),
 "N08_unsolved_lp_refuses": ("statexplore/analysis/glm.py", "    if res.status != 0 or -res.fun < 1e-7:\n        return 0", "    if res.status != 0:\n        return 1\n    if -res.fun < 1e-7:\n        return 0", "tests\\test_b2_hist_partial.py", "aud7_n07"),
 "N14_no_partial_unlink": ("statexplore/core/project.py", "                finally:\n                    part.unlink(missing_ok=True)", "                finally:\n                    pass", "tests\\test_b2_hist_partial.py", "aud7_n14"),
 "N19_one_letter_dropped": ("statexplore/gui/pages/analysis_builder.py", "words = [w for w in raw if len(w) > 1] or raw", "words = [w for w in raw if len(w) > 1]", "tests\\test_b2_hist_partial.py", "aud7_n19"),
 "A307_signed_rank_accepts_ordinal": ("statexplore/analysis/rank.py", "        if signed and ordinal:", "        if False and ordinal:", "tests\\test_b2_hist.py", "aud3_07"),
 "A3N08_between_codes_mapping": ("statexplore/analysis/rank.py", "    return below + 0.5", "    return float(below)", "tests\\test_b2_hist.py", "c28"),
 "A305_position_is_code": ("statexplore/analysis/rank.py", "str(c), i + 1) for i, (c, lab)", "str(c), float(c)) for i, (c, lab)", "tests\\test_b2_hist_partial.py", "aud3_05"),
 "W114_screening_student_only": ("statexplore/core/typed_result.py", "if result.kind not in (\"t_independent\", \"t_welch\"):", "if result.kind not in (\"t_independent\",):", "tests\\test_b2_hist_partial.py", "w1_aud_14"),
 "B403_linear_search": ("statexplore/design/power.py", "lo, hi = hi, min(kmax, max(1, hi * 2))", "lo, hi = hi, min(kmax, hi + 1)", "tests\\test_b2_hist_partial.py", "aud4b_03"),
 "D02_c44_no_zero_limitation": ("statexplore/core/registry.py", "\"log link only\", _ZERO_COUNT_REFUSAL), roles", "\"log link only\"), roles", "tests\\test_b2_hist.py", "count_glm_limitations"),
 "D03_prediction_never": ("statexplore/core/registry.py", "prediction=spec.key in PREDICTION_KEYS)", "prediction=False)", "tests\\test_b2_hist.py", "prediction_operation"),
 "D01_loop_stops_on_error": ("statexplore/core/persistence.py", "        except OSError:\n            continue", "        except OSError:\n            return", "tests\\test_b2_hist.py", "aud4b_12b"),
 "A409_c13_orientation_swapped": ("statexplore/analysis/robust.py", "contrast = paste(sx_lv[j], \\\"-\\\", sx_lv[i]), estimate = est,", "contrast = paste(sx_lv[j], \\\"-\\\", sx_lv[i]), estimate = -est,", "tests\\test_b2_hist.py", "c13_orientation"),
 "A409_boot_bound_off": ("statexplore/analysis/robust.py", "    if B * n > BOOT_WORK_LIMIT:", "    if False:", "tests\\test_b2_hist.py", "c14_design"),
}
names = sys.argv[1:] or list(M)
for name in names:
    rel, old, new, tfile, k = M[name]
    d = BASE / name
    if d.exists():
        shutil.rmtree(d)
    shutil.copytree(SRC, d / "src", ignore=shutil.ignore_patterns("__pycache__"))
    f = d / "src" / rel
    s = f.read_text(encoding="utf-8")
    n = s.count(old)
    if n != 1:
        print(name, "ANCHOR COUNT", n); continue
    f.write_text(s.replace(old, new), encoding="utf-8", newline="")
    win = "E:\\sx_b2_work\\hist\\mut\\" + name + "\\src"
    r = subprocess.run(["cmd.exe", "/c", f"E:\\sx_b2_work\\hist\\tm.bat {win} E:\\sx_b2_hist m{name[:6]} {tfile} -k {k}"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    (BASE / f"{name}.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
    tail = [l for l in (r.stdout + r.stderr).splitlines() if " passed" in l or " failed" in l or "error" in l.lower()][-1:]
    print(name, "KILLED" if " failed" in "".join(tail) else "SURVIVED", tail)
