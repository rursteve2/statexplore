"""ALPHA3-AUD18 corrections: the versioning rule of the typed records, enforced (AUD18-01), and discriminating Mauchly
provenance labels (AUD18-02).

The rule (docs/w1/W1_02_06_REPORT.md section 13): every change of the typed-record LAYOUT gets a new schema version,
a recorded per-kind layout fingerprint, an explicit reader for the previous version and a genuine fixture of that
version (records written at fit time by the build that produced it, from a `git archive` export) that reads as stored.
"""
from __future__ import annotations

import hashlib
import json

import pytest

from statexplore.core import typed_result as tr
from statexplore.core.schema import AnalysisResult
from statexplore.core.typed_adapters import ADAPTERS, MAUCHLY_ALGORITHM
from statexplore.core.typed_result import TypedResultError, typed_record, verify_stored
from w103_util import A3

FINGERPRINTS = A3 / "layout_fingerprints.json"
AF = A3 / "raf23913" / "af23913_records.json"
AF_SHA = "feb0285f97ceb5c9ecf89ddd9aceeb4d73b8179efab7b1bf08b79255372195bd"
A82RM = A3 / "a82cda5" / "a82_rm_records.json"
A82RM_SHA = "5d66be8f7761919f7133f162d34e86e8ed1ef0df58d9bfb18f5411169bf94c18"
# the genuine fixture of the CURRENT schema: every typed kind, written at fit time by the build that introduced it
# (beta.3, C23: 0.11, assoc_table records carry descriptives.adjusted_residuals)
CURRENT_REL = "r78eeac9/78eeac9_records.json"
CURRENT_SHA = "5cb1183fec3b4e5bb33ef994c6234e1e279f5b4944ebc9b5d682e41d70d521b3"
FDE = ("rfde7ec8/fde7ec8_records.json", "48d4823450968b5c8cff3240c6ef0a627e3735618bed6fe7d66cdd4652685e29")
R3FE = ("r3fe9a94/3fe9a94_records.json", "0ff9ff306ba78eceb586f89c5ee2cc963806fdc0fd84bba51749cd414189af7d")
# B2-INT-01 (beta.2): the 0.10 typed kinds added by Beta.2 (C23 / C24 / C27 retained legacy association analyses,
# 'assoc_table' in every request variant and 'assoc_2x2'), written at fit time by ee01adb; schema unchanged (additions)
REE01 = ("ree01adb/ee01adb_assoc_records.json", "8d0ba57322218966f6bf360f35fc7d253916c383d2e915fe70b91955fea14d59")
# EXT-A5-03: the second 0.9 layout, written by v1.4.0-alpha.5 (8d0a0c6) without a schema increment
R8D0 = ("r8d0a0c6/8d0a0c6_records.json", "472c096c08f8b77259330bef8bc32d233ae83e6b9e147f9886afcb0f4198b830")
# genuine fixtures per schema version (file, SHA-256); every fingerprinted schema that is not current must be here
SCHEMA_FIXTURES = {
    "sx-typed-result/0.5-provisional": [("a82cda5/a82_records.json",
                                         "1a5305d0d4480cb1e754da71d1b5572bd669fe2b0631a51a15d0843d65330922"),
                                        ("a82cda5/a82_rm_records.json", A82RM_SHA)],
    "sx-typed-result/0.6-provisional": [("r41491ee/r41491ee_records.json",
                                         "d0ce99cfa3055a5f461465fd866da7bc8d5f82a19ed5f78bc6c18d68a907a143"),
                                        ("r577908e/r577908e_records.json",
                                         "db7d703abeecbc2ada48fb2707984d189e17c3b91f5b15f672aabb68803eebf4")],
    "sx-typed-result/0.7-provisional": [("rb01506e/b01506e_records.json",
                                         "7465ceb1673f77a47261a3415e5a6296b3a0e7ac710c5788c37e9af910b1df76")],
    "sx-typed-result/0.8-provisional": [("raf23913/af23913_records.json", AF_SHA)],
    # 0.9 (ATA-X14 corrections): + lm_robust, boot_* kinds; every 0.8 kind's layout unchanged (its fingerprints equal)
    "sx-typed-result/0.9-provisional": [R3FE, R8D0],
    # 0.10 (alpha.6, EXT-A5-03): lm prediction intervals always carry status / review; platform-independent derived values
    "sx-typed-result/0.10-provisional": [FDE, REE01],
    # 0.11 (beta.3, C23): assoc_table + descriptives.adjusted_residuals; every other kind's layout unchanged
    "sx-typed-result/0.11-provisional": [(CURRENT_REL, CURRENT_SHA)],
}
HISTORIC = {"sx-typed-result/0.8-provisional", "sx-typed-result/0.9-provisional",
            "sx-typed-result/0.10-provisional"}                                       # fingerprinted versions can be
#                                                                                    added, never removed


def _read(rel, sha):
    p = A3 / rel
    assert hashlib.sha256(p.read_bytes()).hexdigest() == sha, f"fixture bytes changed: {rel}"
    return json.loads(p.read_text(encoding="utf-8"))


def _paths(obj, prefix=""):
    out = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.add(f"{prefix}.{k}")
            out |= _paths(v, f"{prefix}.{k}")
    elif isinstance(obj, list):
        for v in obj:
            out |= _paths(v, f"{prefix}[]")
    return out


def _current_corpus() -> dict:
    """Every genuine fixture of the current schema, merged (case names are unique across them)."""
    data: dict = {}
    for rel, sha in SCHEMA_FIXTURES[tr.TYPED_SCHEMA]:
        part = _read(rel, sha)
        assert not set(part) & set(data), f"duplicate case names in {rel}"
        data.update(part)
    return data


def layout_fingerprints() -> dict[str, str]:
    """case -> SHA-256 of the sorted key paths of the FRESH record of that genuine result of the current schema's
    fixtures (per kind, not a union)."""
    data = _current_corpus()
    return {case: hashlib.sha256("\n".join(sorted(_paths(typed_record(AnalysisResult.from_dict(d["result"]),
                                                                       origin="migrated")))).encode()).hexdigest()
            for case, d in data.items()}


# ------------------------------------------------------------------------------------------------ AUD18-01

def test_aud18_01_corpus_covers_every_typed_kind():
    data = _current_corpus()
    kinds = {d["kind"] for d in data.values()}
    assert set(ADAPTERS) | set(tr._TEST_TABLE) <= kinds, sorted(set(ADAPTERS) | set(tr._TEST_TABLE) - kinds)
    assert all(d["typed"]["schema"] == tr.TYPED_SCHEMA for d in data.values())
    assert all(d["typed"]["schema"] == "sx-typed-result/0.8-provisional"
               for d in _read("raf23913/af23913_records.json", AF_SHA).values())


def test_x14_a_kind_layout_unchanged_by_09_keeps_its_08_fingerprint():
    """0.9 only added kinds (ATA-X14): the per-kind fingerprint of every 0.8 case is the same in 0.9."""
    recorded = json.loads(FINGERPRINTS.read_text(encoding="utf-8"))
    old, new = recorded["sx-typed-result/0.8-provisional"], recorded["sx-typed-result/0.9-provisional"]
    assert old and all(new[case] == fp for case, fp in old.items()), sorted(c for c in old if new.get(c) != old[c])
    assert set(new) - set(old) == {"glm_poisson_exposure", "lm_robust", "boot_mean", "boot_paired", "boot_two_group"}


def test_aud18_01_layout_fingerprint_per_kind_and_schema():
    recorded = json.loads(FINGERPRINTS.read_text(encoding="utf-8"))
    assert HISTORIC <= set(recorded), "a recorded layout fingerprint was removed"
    assert tr.TYPED_SCHEMA in recorded, "new schema version without recorded per-kind layout fingerprints"
    fresh = layout_fingerprints()
    changed = sorted(c for c in fresh if recorded[tr.TYPED_SCHEMA].get(c) != fresh[c])
    assert not changed, f"typed-record layout changed without a schema bump for: {changed}"
    assert set(recorded[tr.TYPED_SCHEMA]) == set(fresh)


def test_aud18_01_every_older_version_has_a_reader_and_reads_its_genuine_records():
    recorded = json.loads(FINGERPRINTS.read_text(encoding="utf-8"))
    older = (set(recorded) | set(SCHEMA_FIXTURES)) - {tr.TYPED_SCHEMA}
    assert set(recorded) - {tr.TYPED_SCHEMA} <= set(SCHEMA_FIXTURES), "an older fingerprinted version has no fixture"
    for schema in sorted(older):
        assert schema in tr.READABLE_SCHEMAS, f"{schema} is no longer readable"
        tr.schema_projections(schema)                      # an explicit reader, never the identity default
        for rel, sha in SCHEMA_FIXTURES[schema]:
            for case, d in _read(rel, sha).items():
                rec = d.get("typed")
                if rec is None:
                    continue
                assert rec["schema"] == schema, (rel, case)
                verify_stored(rec, AnalysisResult.from_dict(d["result"]))


def test_aud18_01_genuine_current_records_read_as_stored():
    assert tr.TYPED_SCHEMA in SCHEMA_FIXTURES, "the current schema has no genuine fixture"
    n = 0
    for rel, sha in SCHEMA_FIXTURES[tr.TYPED_SCHEMA]:
        for case, d in _read(rel, sha).items():
            assert d["typed"]["schema"] == tr.TYPED_SCHEMA and d["typed"]["origin"] == "at_fit", (rel, case)
            verify_stored(d["typed"], AnalysisResult.from_dict(d["result"]))
            n += 1
    assert n >= len(set(ADAPTERS) | set(tr._TEST_TABLE))


def test_aud18_01_a_readable_schema_without_a_reader_is_refused(monkeypatch):
    with pytest.raises(TypedResultError, match="no reader"):
        tr.schema_projections("sx-typed-result/99.0-unknown")
    data = _read("raf23913/af23913_records.json", AF_SHA)["lm"]
    rec = dict(data["typed"], schema="sx-typed-result/99.0-unknown")
    monkeypatch.setattr(tr, "READABLE_SCHEMAS", tr.READABLE_SCHEMAS + ("sx-typed-result/99.0-unknown",))
    with pytest.raises(TypedResultError, match="no reader"):
        verify_stored(rec, AnalysisResult.from_dict(data["result"]))


# ------------------------------------------------------------------------------------------------ AUD18-02

NEW = ("Mauchly W from car (summary.Anova.mlm); p as stats::mauchly.test on the term's orthonormal contrasts "
       "(Anderson's approximation)")
OLD = ("Mauchly W and p from car (summary.Anova.mlm), as computed before 1.4.0-alpha.3 (that p differs from R's "
       "contrast-based mauchly.test for terms with 3+ contrasts)")


def _labels(rec):
    return ({x["algorithm"] for x in rec["assessment"] if x["check"].startswith("Sphericity:")},
            {x["algorithm"] for x in rec["diagnostics"] if x["check"].startswith("Mauchly")})


def test_aud18_02_exact_labels_for_new_and_old_records():
    assert MAUCHLY_ALGORITHM == {"stats_contrasts": NEW, "car": OLD}
    new = _read("raf23913/af23913_records.json", AF_SHA)["anova_rm"]
    rec = typed_record(AnalysisResult.from_dict(new["result"]), origin="migrated")
    assert rec["mauchly_method"] == "stats_contrasts" and _labels(rec) == ({NEW}, {NEW})
    old = _read("rb01506e/b01506e_records.json", "7465ceb1673f77a47261a3415e5a6296b3a0e7ac710c5788c37e9af910b1df76")["rm_3x3"]
    rec = verify_stored(old["typed"], AnalysisResult.from_dict(old["result"]))
    assert rec["mauchly_method"] == "car" and _labels(rec) == ({OLD}, {OLD})


def test_aud18_02_two_level_rm_has_no_mauchly_method():
    d = _read("raf23913/af23913_records.json", AF_SHA)["anova_rm_two_level"]
    res = AnalysisResult.from_dict(d["result"])
    assert not any(t.name.startswith("Sphericity") for t in res.tables)
    assert "mauchly_method" not in typed_record(res, origin="migrated")


@pytest.mark.parametrize("case", ["anova_rm", "anova_mixed"])
def test_aud18_02_genuine_05_rm_records_read_as_stored(case):
    d = _read("a82cda5/a82_rm_records.json", A82RM_SHA)[case]
    assert d["typed"]["schema"] == "sx-typed-result/0.5-provisional"
    fresh = verify_stored(d["typed"], AnalysisResult.from_dict(d["result"]))
    assert fresh["mauchly_method"] == "car" and _labels(fresh) == ({OLD}, {OLD})
