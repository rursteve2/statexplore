"""Shared cases of the v1.8.0 teaching and export tests: definitions on the reference inputs (tests/fixtures/v180/inputs),
one R session, a project with the results, and a fresh `Rscript --vanilla` run with the application's own libraries."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from statexplore.analysis.meta.model import Decision, ExclusionSet, Synthesis
from statexplore.core.importers import import_file

FIX = Path(__file__).resolve().parent / "fixtures" / "v180"
INP = FIX / "inputs"
BIN = {"study": "study", "event_t": "event_T", "total_t": "total_T", "event_c": "event_C", "total_c": "total_C"}
CON = {"study": "study", "mean_t": "mean_T", "sd_t": "sd_T", "n_t": "n_T", "mean_c": "mean_C", "sd_c": "sd_C", "n_c": "n_C"}


def binary(measure="RR", extra=None, **kw):
    return Synthesis(measure=measure, columns={**BIN, **(extra or {})}, direction_confirmed=True, **kw)


def continuous(measure="SMD", **kw):
    return Synthesis(kind="continuous", measure=measure, columns=dict(CON), direction_confirmed=True, **kw)


def generic(**kw):
    cols = {"study": "study", "yi": "yi", "se": "se", **kw.pop("extra", {})}
    return Synthesis(kind="generic", measure="GEN", columns=cols, direction_confirmed=True, **kw)


ALL = ("DL", "knha", "z", "common")
CASES = {
    "rr_reml": ("restraints", lambda: binary(sensitivities=ALL)),
    "rr_common": ("restraints", lambda: binary(model="common")),
    "rr_z90": ("restraints", lambda: binary(test="z", level=0.9)),
    "or_mh": ("restraints", lambda: binary("OR", model="mh")),
    "rd_swapped": ("restraints", lambda: binary("RD", swap_arms=True)),
    "setting": ("restraints", lambda: binary(extra={"moderator": "setting"}, moderator_type="subgroup")),
    "excluded": ("restraints", lambda: binary(decisions=(Decision(3, "exclude", "other outcome"),), exclusion_sets=(
        ExclusionSet("Without two wards", (1, 2), "high risk of bias", False),))),
    "no_change": ("restraints", lambda: binary(decisions=(Decision(3, "exclude", "other outcome", label="Ward-03"),),
                                               exclusion_sets=(ExclusionSet("Ward 3 again", (3,), "check", False),
                                                               ExclusionSet("Ward 1 and 3", (1, 3), "check")))),
    "z01_half": ("Z01", lambda: binary(sparse="add_half")),
    "z01_mh": ("Z01", lambda: binary(model="mh")),
    "z03_mh": ("Z03", lambda: binary(model="mh")),
    "g": ("continuous", lambda: continuous("SMD")),
    "md": ("continuous", lambda: continuous("MD")),
    "two": ("two_equal", lambda: generic()),
    "generic": ("generic", lambda: generic(extra={"moderator": "moderator"}, moderator_type="continuous", egger=True,
                                           generic_mean_difference=True)),
    "single": ("restraints", lambda: binary(decisions=tuple(Decision(r, "exclude", "not needed") for r in range(2, 13)))),
}


def dataset(name: str):
    return import_file(INP / f"{name}.csv")


def rscript(folder: Path, name: str) -> subprocess.CompletedProcess:
    """A fresh R without the program: only the package libraries, `--vanilla`, working folder = the file's folder. The
    proxy variables point to a closed local port, so a download attempt fails."""
    from statexplore.rbridge.locate import find_rscript, r_library, r_libs_env

    env = dict(os.environ, R_LIBS=r_libs_env(str(r_library())), http_proxy="http://127.0.0.1:9", https_proxy="http://127.0.0.1:9")
    return subprocess.run([str(find_rscript()), "--vanilla", name], cwd=folder, env=env, capture_output=True, text=True,
                          encoding="utf-8", timeout=100)


class Lab:
    """Fits each case once and keeps it in a project of its own."""

    def __init__(self, folder: Path):
        from statexplore.analysis.session import RSession
        from statexplore.rbridge.worker import RWorker

        self.worker = RWorker()
        self.worker.start()
        self.folder, self.done = folder, {}
        self.session = RSession(self.worker, folder / "session")

    def project(self, ds, syn):
        from statexplore.analysis.meta import engine as E
        from statexplore.analysis.meta.state import MetaSlot
        from statexplore.core.project import Project

        res, _ = E.fit(self.session, ds, syn)
        p = Project(ds)
        p.results.append(res)
        slot = p.meta.add(MetaSlot(syn))
        slot.record_fit(res, ds)
        return p, res

    def case(self, name: str):
        if name not in self.done:
            source, make = CASES[name]
            self.done[name] = self.project(dataset(source), make())
        return self.done[name]

    def close(self) -> None:
        self.worker.stop()
