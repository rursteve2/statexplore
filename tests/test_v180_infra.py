"""v1.8.0 workstream infra: the pinned meta-analysis R library (OWN-180-05) and project format 6."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LOCK = {"metafor": ("5.2-1", "a245333e4fa3c548625b40cf759e7f62416b837130a02855b2ba8e32fb26cda3"),      # SPEC section 3
        "metadat": ("1.6-0", "328cf00f640b0e789e70814b62acccff244f0bd9c04264804705dde1f4225710"),
        "mathjaxr": ("2.0-0", "77da8c606e16300aa88c88b7ff037036b68f403a1e6805efcf4ec27b5427f935"),
        "pbapply": ("1.7-5", "80d68b04bf3327bf9bd5e7b9598813a29912ccf6493ad5216037b6e5b4ce1ada"),
        "digest": ("0.6.39", "f5f20228e3e75ab39b62018e9d8acfa2075c49fbbd346e9c5eb1ac3f82be4ef6")}


def _lock(name: str) -> dict:
    return json.loads((ROOT / "r" / name).read_text(encoding="utf-8"))


def _library() -> Path | None:
    from statexplore.rbridge import locate

    return next((Path(d) for d in [*locate.r_library_extras(), locate.r_library()]
                 if all((Path(d) / p).is_dir() for p in LOCK)), None)


def test_lock_pins_versions_hashes_licenses():
    lock = _lock("packages_v180_additions.lock.json")
    assert lock["packages"] == {k: v for k, (v, _h) in LOCK.items()}
    assert lock["sha256"] == {k: h for k, (_v, h) in LOCK.items()}
    assert lock["license"] == {p: "GPL-3" if p == "mathjaxr" else "GPL (>= 2)" for p in LOCK}
    assert set(lock["source"]) == set(LOCK) and "archived" in lock["archive_required"]
    older = [_lock(n) for n in ("packages.lock.json", "packages_v160_additions.lock.json",
                                "packages_v170_additions.lock.json")]
    for old in older:
        assert lock["R"] == old["R"] and not set(LOCK) & set(old["packages"])     # never replaces an earlier package
    notices = (ROOT / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
    for p, (v, _h) in LOCK.items():
        assert f"{p} {v}" in notices and f"cran.r-project.org/package={p}" in notices
    assert "MathJax 4.0.0" in notices and "Apache-2.0" in notices


def test_library_on_disk_matches_lock():
    lib = _library()
    if lib is None:
        pytest.skip("the v1.8.0 packages are not in the application's R libraries")
    for p, (v, _h) in LOCK.items():
        assert f"\nVersion: {v}\n" in (lib / p / "DESCRIPTION").read_text(encoding="utf-8"), p
    archive = os.environ.get("SX180_RPKG_ARCHIVE")                    # development machine only
    for p, (v, h) in LOCK.items() if archive else ():
        assert hashlib.sha256((Path(archive) / f"{p}_{v}.zip").read_bytes()).hexdigest() == h, p


def test_library_is_wired_last_and_merged_by_the_build(tmp_path):
    from statexplore.rbridge import locate

    lib, lock = locate.ADDITION_LIBRARIES[-1]
    assert (lib, lock) == (locate.DEFAULT_R_LIB_V180, locate.ADDITIONS_LOCK_V180)
    assert lib == ROOT / "r/library_v180" and lock == ROOT / "r/packages_v180_additions.lock.json"
    src = (ROOT / "src/statexplore/rbridge/locate.py").read_text(encoding="utf-8")
    assert 'DEFAULT_R_LIB_V180 = APP_DIR / ("rlib" if FROZEN else "r/library_v180")' in src
    if not lib.is_dir():
        pytest.skip("r/library_v180 not present")
    spec = importlib.util.spec_from_file_location("sx_build_v180", ROOT / "packaging" / "build.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    dest = tmp_path / "rlib"
    dest.mkdir()
    assert b.merge_extra_library(dest, lib, lock, dest) == sorted(LOCK)
    assert not (dest / "mathjaxr" / "doc").exists()                   # as THIRD-PARTY-NOTICES.md says about MathJax
    with pytest.raises(SystemExit, match="replace baseline"):
        b.merge_extra_library(dest, lib, lock, tmp_path / "d2")


@pytest.mark.r
def test_worker_fits_reml_without_version_check():
    """Equal sampling variances: mu = mean(y), REML tau2 = var(y) - v exactly. metafor's CRAN version check runs only
    in interactive R; the worker is not interactive."""
    from statexplore.rbridge.locate import find_rscript
    from statexplore.rbridge.worker import RWorker

    if find_rscript() is None or _library() is None:
        pytest.skip("R or the v1.8.0 packages not present")
    with RWorker() as w:
        r = w.run("f <- metafor::rma.uni(yi = c(0.1, 0.3, 0.5, 0.9), vi = rep(0.01, 4), method = 'REML')\n"
                  "sx_result <- list(mu = as.numeric(f$beta), tau2 = f$tau2, i = interactive(),"
                  " v = as.character(utils::packageVersion('metafor')))", packages=["metafor"], isolate=True)
    assert abs(r.result["mu"] - 0.45) < 1e-8 and abs(r.result["tau2"] - (0.35 / 3 - 0.01)) < 1e-6
    assert r.result["i"] is False and r.result["v"] == "5.2.1" and r.warnings == []
