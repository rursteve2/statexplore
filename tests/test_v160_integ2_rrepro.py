"""v1.6.0 workstream J (integ2): exact R reproduction of the v1.6.0 result kinds (07: "full unchanged reproduction
scripts separate from the concise 'Your analysis in R'").

One result per family runs through its production route, is exported by the Reports orchestration as the self-checking
R reproducibility bundle (format "R", data included with consent), and the bundle's script is run in a FRESH native
Rscript process (--vanilla; R_LIBS = the pinned baseline library + the approved additions library). The tables the
fresh run writes must equal the stored result's tables (every number, rtol 1e-9) -- the same oracle as the inherited
tests/test_export.py::test_O_exported_r_scripts_reproduce_results. The concise "Your analysis in R" view is a separate
view (code_views.result_views 'educational' vs 'complete')."""
from __future__ import annotations

import json
import os
import subprocess

import numpy as np
import pytest

from statexplore.core.project import Project

from test_v160_integ2_studio import run_key  # noqa: E402

FAMILY_SAMPLE = ["rel_alpha", "rel_omega", "agree_kappa", "agree_icc", "agree_ba", "fa_efa", "fa_pca",
                 "mixed_structured", "mixed_longitudinal", "mlmed_mediation", "mlmed_moderation"]


def _numbers(rows) -> list[float]:
    out = []
    for row in rows:
        out += [float(v) for v in row if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v]
    return out


@pytest.mark.r
@pytest.mark.parametrize("key", FAMILY_SAMPLE)
def test_J_X_full_reproduction_script_reruns_in_fresh_native_R(key, r_session, tmp_path):
    from statexplore.export import exporters
    from statexplore.export.code_views import result_views
    from statexplore.rbridge.locate import find_rscript, r_library, r_libs_env

    ds, res = run_key(key, r_session, tmp_path)
    proj = Project(ds)
    proj.add_result(res, {})
    views = result_views(res, ds, proj)
    assert views["complete"].text == res.script and views["educational"].text
    assert views["educational"].text != views["complete"].text           # concise view is a separate script
    written = exporters.export(proj, [res.id], tmp_path / "export", {"R"}, include_data=True)
    sub = f"{exporters.slug(res.title)}_{res.id}"
    folder = written[-1].parent / sub
    script = folder / f"{sub}.R"
    assert script in written, [p.name for p in written]
    env = dict(os.environ, R_LIBS=r_libs_env(str(r_library())))
    done = subprocess.run([str(find_rscript()), "--vanilla", script.name], cwd=folder, env=env, capture_output=True,
                          text=True, timeout=900)
    assert done.returncode == 0, done.stderr[-3000:]
    out = json.loads((folder / f"result_{res.id}.json").read_text(encoding="utf-8"))
    fresh = {t["name"]: t for t in out["tables"]}
    leaves = []

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, (int, float)) and not isinstance(x, bool) and x == x:
            leaves.append(float(x))
    walk(out)
    leaves = np.array(sorted(set(leaves)))
    checked = 0
    for t in res.tables:
        ft = fresh.get(t.name)
        if ft is None:
            # a table labelled after the fit in Python (e.g. the mlmed indirect / simple-slope tables): every number
            # must be a number the fresh R run produced (supplement / contrast table), rtol 1e-9
            keep = [j for j, c in enumerate(t.columns) if c != "w"]     # w: the DECLARED moderator values
            if "w" in t.columns:
                declared = [float(x) for x in str((res.inputs.get("options") or {}).get("w_values", "")).split(",")
                            if x.strip()]
                assert [r[t.columns.index("w")] for r in t.rows if r[t.columns.index("w")] is not None] == declared
            for v in _numbers([[r[j] for j in keep] for r in t.rows]):
                near = leaves[np.isclose(leaves, v, rtol=1e-9, atol=1e-12)]
                assert near.size, (key, t.name, v)
            checked += 1
            continue
        cols = list(ft["columns"])
        rows = list(zip(*[ft["data"][c] if isinstance(ft["data"][c], list) else [ft["data"][c]] for c in cols]))
        np.testing.assert_allclose(_numbers(rows), _numbers(t.rows), rtol=1e-9, atol=1e-12,
                                   err_msg=f"{key}: {t.name}")
        checked += 1
    assert checked == len(res.tables) >= 1
