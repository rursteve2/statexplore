"""v1.6.0 X04 / OWN-160-05: the approved-additions R library (r/library_v160) is wired without changing worker.R or
the baseline lock. Oracles: the pinned SHA-256 values (ATA WORKER_R_PIN / BASELINE_LOCK_PIN, archived GLMMadaptive
ZIP), the DESCRIPTION files on disk and R's own find.package()/packageVersion() in a fresh worker."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from statexplore.rbridge import locate

ROOT = Path(__file__).resolve().parents[1]
WORKER_R_PIN = "d7fe1f46f05448d93014014778a7df1d0565edabf909f50d54f77f1b494ac5f5"
BASELINE_LOCK_PIN = "812edbf6d075e952196c798ed40a95b10b3d622c147d68f8493621bee0c84823"
GLMMADAPTIVE_ZIP_SHA = "66438956e8c20496e9ea0cfd726e61979b8cf1a176cf9459fdadd20f2a4d38fe"


def _build_module():
    spec = importlib.util.spec_from_file_location("sx_build_under_test", ROOT / "packaging" / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_X04_worker_r_and_baseline_lock_unchanged():
    assert hashlib.sha256((ROOT / "src/statexplore/r/worker.R").read_bytes()).hexdigest() == WORKER_R_PIN
    assert hashlib.sha256((ROOT / "r/packages.lock.json").read_bytes()).hexdigest() == BASELINE_LOCK_PIN


def test_X04_additions_lock_lists_only_glmmadaptive():
    lock = json.loads((ROOT / "r/packages_v160_additions.lock.json").read_text(encoding="utf-8"))
    assert lock["packages"] == {"GLMMadaptive": "0.9-9"}
    assert lock["sha256"] == {"GLMMadaptive": GLMMADAPTIVE_ZIP_SHA}
    base = json.loads((ROOT / "r/packages.lock.json").read_text(encoding="utf-8"))
    assert lock["R"] == base["R"]
    assert not set(lock["packages"]) & set(base["packages"])      # an addition never names a baseline package


def test_X04_extra_library_default_and_override(monkeypatch, tmp_path):
    monkeypatch.delenv("STATEXPLORE_R_LIB_EXTRA", raising=False)
    assert locate.r_library_extra() == ROOT / "r" / "library_v160"          # source run default
    monkeypatch.setenv("STATEXPLORE_R_LIB_EXTRA", str(tmp_path))
    assert locate.r_library_extra() == tmp_path
    assert locate.r_libs_env(None) == str(tmp_path)
    import os
    assert locate.r_libs_env(f"A{os.pathsep}{tmp_path}") == os.pathsep.join([str(tmp_path), "A"])   # kept, no dup


def test_X04_frozen_default_is_bundle_library():
    # frozen builds merge the additions into rlib/, so the extra default is the bundle library itself
    src = (ROOT / "src/statexplore/rbridge/locate.py").read_text(encoding="utf-8")
    assert 'DEFAULT_R_LIB_EXTRA = APP_DIR / ("rlib" if FROZEN else "r/library_v160")' in src


def _mkpkg(lib: Path, name: str, version: str) -> None:
    (lib / name).mkdir(parents=True)
    (lib / name / "DESCRIPTION").write_bytes(f"Package: {name}\nVersion: {version}\n".encode())


def test_X04_build_merge_refuses_clash_and_lock_mismatch(tmp_path):
    b = _build_module()
    base, extra, dest = tmp_path / "base", tmp_path / "extra", tmp_path / "dest"
    _mkpkg(base, "lme4", "1.0")
    _mkpkg(extra, "GLMMadaptive", "0.9-9")
    dest.mkdir()
    lock = tmp_path / "lock.json"
    lock.write_bytes(json.dumps({"packages": {"GLMMadaptive": "0.9-9"}}).encode())
    assert b.merge_extra_library(base, extra, lock, dest) == ["GLMMadaptive"]
    assert (dest / "GLMMadaptive" / "DESCRIPTION").is_file()
    # adverse: version differs from the lock
    lock.write_bytes(json.dumps({"packages": {"GLMMadaptive": "0.9-8"}}).encode())
    with pytest.raises(SystemExit, match="does not match its lock"):
        b.merge_extra_library(base, extra, lock, tmp_path / "d2")
    # adverse: an addition that would replace a baseline package
    _mkpkg(extra, "lme4", "9.9")
    lock.write_bytes(json.dumps({"packages": {"GLMMadaptive": "0.9-9", "lme4": "9.9"}}).encode())
    with pytest.raises(SystemExit, match="replace baseline"):
        b.merge_extra_library(base, extra, lock, tmp_path / "d3")
    # adverse: lock names packages but the library is missing
    with pytest.raises(SystemExit, match="missing"):
        b.merge_extra_library(base, tmp_path / "nope", lock, tmp_path / "d4")
    # no lock, no library: nothing to merge (pre-1.6 checkouts)
    assert b.merge_extra_library(base, tmp_path / "nope", tmp_path / "nolock.json", tmp_path / "d5") == []


_PROBE = """
sx_result <- list(lp = .libPaths(), ga = utils::packageDescription("GLMMadaptive")$Version,
                  ga_path = find.package("GLMMadaptive"), jl = utils::packageDescription("jsonlite")$Version,
                  jl_path = find.package("jsonlite"), lme4_path = find.package("lme4"),
                  loaded = isNamespaceLoaded("GLMMadaptive") || requireNamespace("GLMMadaptive", quietly = TRUE))
"""


def _probe(env: dict[str, str] | None = None) -> dict:
    from statexplore.rbridge.worker import RWorker
    if locate.find_rscript() is None:
        pytest.skip("R is not installed")
    w = RWorker(extra_env=env)
    w.start()
    try:
        r = w.request("run", {"script": _PROBE, "packages": ["GLMMadaptive"]})
        return {"res": r.result, "warnings": r.warnings, "versions": r.versions}
    finally:
        w.stop()


def _norm(p: str | Path) -> str:
    import os
    return os.path.normcase(os.path.realpath(str(p))).replace("\\", "/").rstrip("/")


@pytest.mark.r
def test_X04_glmmadaptive_loads_in_worker_source_run(monkeypatch):
    monkeypatch.delenv("STATEXPLORE_R_LIB_EXTRA", raising=False)
    if not (ROOT / "r" / "library_v160" / "GLMMadaptive").is_dir():
        pytest.skip("approved additions library r/library_v160 is not present")
    out = _probe()
    res = out["res"]
    assert res["loaded"] is True and res["ga"] == "0.9-9"
    assert out["warnings"] == []
    lp = [_norm(p) for p in res["lp"]]
    assert lp[0] == _norm(locate.r_library())                       # baseline first ...
    assert lp[1] == _norm(locate.r_library_extra())                  # ... then the additions
    assert _norm(res["ga_path"]).startswith(_norm(locate.r_library_extra()))
    assert _norm(res["lme4_path"]).startswith(_norm(locate.r_library()))
    base = json.loads((ROOT / "r/packages.lock.json").read_text(encoding="utf-8"))
    assert res["jl"] == base["packages"]["jsonlite"]
    assert out["versions"]["packages"]["GLMMadaptive"] == "0.9.9"     # worker provenance uses packageVersion()


@pytest.mark.r
def test_X04_extra_library_cannot_mask_baseline(tmp_path):
    """Adverse control: an extra library holding a fake jsonlite 0.0.1 must not win over the baseline jsonlite."""
    fake = tmp_path / "extra"
    _mkpkg(fake, "jsonlite", "0.0.1")
    if not (ROOT / "r" / "library_v160" / "GLMMadaptive").is_dir():
        pytest.skip("approved additions library r/library_v160 is not present")
    import shutil
    shutil.copytree(ROOT / "r" / "library_v160" / "GLMMadaptive", fake / "GLMMadaptive")
    out = _probe({"STATEXPLORE_R_LIB_EXTRA": str(fake)})
    res = out["res"]
    base = json.loads((ROOT / "r/packages.lock.json").read_text(encoding="utf-8"))
    assert res["jl"] == base["packages"]["jsonlite"] != "0.0.1"
    assert _norm(res["jl_path"]).startswith(_norm(locate.r_library()))
    assert _norm(res["ga_path"]).startswith(_norm(fake))


@pytest.mark.r
def test_X04_package_manager_counts_additions_as_core(monkeypatch, tmp_path):
    """A user may not install a second copy of an approved addition (it is a bundled, core package)."""
    monkeypatch.setenv("STATEXPLORE_USER_LIB_ROOT", str(tmp_path / "userroot"))
    if not (ROOT / "r" / "library_v160" / "GLMMadaptive").is_dir():
        pytest.skip("approved additions library r/library_v160 is not present")
    from statexplore.rbridge import package_manager as P
    inv = P.inventory()
    row = [r for r in inv if r["package"] == "GLMMadaptive"]
    assert row and row[0]["library"] == "core" and row[0]["version"] == "0.9-9"
    assert [r for r in inv if r["package"] == "lme4"][0]["library"] == "core"
