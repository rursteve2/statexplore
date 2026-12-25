"""Release assembler for StatExplore v1.7.0 (private release candidate; successor of mk_release_v160.py).

    python -I tools/release/mk_release_v170.py --spec <spec.json> --out <new folder>      assemble (out must NOT exist)
    python -I tools/release/mk_release_v170.py --spec <spec.json> --check                verify every input and gate,
                                                                                         write nothing (scratch removed)

It NEVER builds, tags or publishes: every application archive is an already-built, already-qualified input, copied
byte-for-byte after its SHA-256 has been checked twice (the spec's expected value and the qualified manifest). The
spec (developer-only JSON, never copied into an output) names every input by path + expected SHA-256:

    {"version": "1.7.0", "commit": "<40 hex>", "epoch": "2026-01-01",
     "qualified_manifest": {"path": ..., "sha256": ...},
     "inputs": {"portable" | "source" | "kit" | "ata_kit" | "runner" | "owner_bundle": {"path": ..., "sha256": ...}},
     "evidence_dir": ..., "records": [...], "cited_list": null, "allow_no_citations": false,
     "identity_file": ..., "allow": null, "opaque_declared": 0,
     "pf": {"v0.19.0" | "v0.19.1": {"private"?: {path, sha256}, "public"?: {path, sha256}}}, "attach_pf_public": false,
     "pf_pending": {"version": "0.19.2", "items": [{"id": "PF192-P01", "what": ...}, ...]}   (optional; default below)
     "r_locks": [...]   (optional; default the three repository locks r/packages*.lock.json)}

Steps (fail closed; any refusal exits 1 and leaves no output folder, `--check` never leaves one):
1. inputs: SHA-256 of every input = spec value = qualified manifest value (by published name); the copy is re-hashed;
   the source ZIP comment is the build commit and every member is under statexplore-<version>/; the portable ZIP's
   _build.json reports this version / commit, clean, candidate null.
2. manifests (ledgers/): EXECUTABLE_MANIFEST.csv (every .exe / .dll / .pyd member of the portable with size and
   SHA-256), RUNTIME_MANIFEST.json (_build.json, R version, bundled R library lock, Python packages, member counts).
3. dependencies and licenses (ledgers/DEPENDENCIES_LICENSES.csv): the R packages read from the portable's own
   rlib/*/DESCRIPTION files (Package / Version / License), cross-checked against the bundle lock and every repository
   lock (version equal, nothing missing); the OWN-170-05 additions lavaan 0.7-4, semTools, pbivnorm and quadprog are
   REQUIRED with the license of r/packages_v170_additions.lock.json; the Python packages of _build.json with the
   license classes of THIRD-PARTY-NOTICES.md; the portable's THIRD-PARTY-NOTICES.md must equal the repository file
   and keep the v1.7.0 SEM row (lavaan / pbivnorm / quadprog / semTools, GPL notice).
4. Permanent Fixtures: v0.19.0 and v0.19.1 are PRESERVED - the committed pins (tools/pf019/expected_*.sha256) must
   equal the constants below and any PF archive given must have exactly the pinned bytes (a different archive under a
   preserved name is a refused replacement); nothing is rebuilt. The cumulative v0.19.2 is PENDING and tracked
   separately (ledgers/PF_v0.19.2_PENDING.json) with unique PF192-P## ids that collide neither with each other, nor with
   a PF campaign id (PF105..PF130), nor with the new v1.7.0 fixture ids (FX170-<name>, ledgers/NEW_FIXTURES_v1.7.0.csv,
   from tests/fixtures/v170/inputs*/); no v0.19.2 archive is accepted as an input.
5. evidence: the deterministic Evidence ZIP of mk_release_v160 (cited evidence paths must be members; inner
   SHA256SUMS_EVIDENCE.txt; sorted members, fixed timestamp / attributes).
6. privacy gate (both must pass, positive controls first):
   a. tools/v160_closeout/identifier_gate.py --self-test, then the withheld-folder token gate over every asset;
   b. this file's descending gate (tools/v161_privacy/host_gate categories: runtime host name, runtime user name in
      path form, USERPROFILE, identity-file e-mails / computers; plus identity-file "names", ANY Windows / POSIX user
      path whose user is not a placeholder, and non-neutral pytest hostname= attributes) over every asset AND every
      ledger: ZIP members at any nesting depth (names, comments, bodies), zlib / gzip / bz2 / xz streams, UTF-16
      forms, and .sxp / SQLite projects opened cell by cell so a ZIP or text stored inside a project is descended too.
      `allow` lines `CATEGORY|<member glob>` declare reviewed residuals (an unused one fails).
7. only then: out/assets/ (published set + SHA256SUMS.txt), out/ledgers/ (+ LEDGERS_SHA256SUMS.txt),
   out/RELEASE_MANIFEST.json. No input path, identity value or host value is written. Same inputs -> same bytes.
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import importlib.util
import io
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path

BUILDER_VERSION = "1.7.0-1"
VERSION = "1.7.0"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def _load(path: Path, name: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


M = _load(HERE / "mk_release_v160.py", "mk_release_v160")          # unchanged helpers (deterministic ZIP, gate, ...)
HG = _load(ROOT / "tools" / "v161_privacy" / "host_gate.py", "host_gate")
Refusal = M.Refusal
sha, sha_file = M.sha, M.sha_file

# ------------------------------------------------------------------------------------------------- predeclared pins
PF_PRESERVED = {   # name -> SHA-256 (= tools/pf019/expected_*.sha256; both sources must agree)
    "StatExplore_Permanent_Fixtures_v0.19.0.zip": "269f2d378453a22df3feb30a43788de757cc57bc2b1f35ea55ad436e30569128",
    "StatExplore_Permanent_Fixtures_v0.19.0.public-1.zip": "f706523e5717144e6ca08f3d5c2bb4e67ae6550d5b762e6fb3c2a60f4c6f6d7a",
    "StatExplore_Permanent_Fixtures_v0.19.1.zip": "a0b17d28cec64f9736d247b5957869d4b6109ede210907b37cbbfcebf6f7f881",
    "StatExplore_Permanent_Fixtures_v0.19.1.public-1.zip": "c6ed26c9463d0c5fba04a60c89aa094f99286e58e2fb34dd90134d9bce41f168",
}
PF_PIN_FILES = ["expected_zip.sha256", "expected_public_zip.sha256", "expected_zip_v0191.sha256",
                "expected_public_zip_v0191.sha256"]
PF_PENDING_DEFAULT = {"version": "0.19.2", "items": [
    {"id": "PF192-P01", "what": "PF130 binding of the v1.6.2 build dc386fb (tests/fixtures/v162/PF130_candidate/bound_v1.6.2-dc386fb)"},
    {"id": "PF192-P02", "what": "PF130 successor binding of the v1.6.3 build 45b4b87 (tests/fixtures/v163/PF130_candidate/bound_v1.6.3-45b4b87)"},
    {"id": "PF192-P03", "what": "PF130 successor binding of the frozen v1.7.0 candidate (after the freeze; owner decision OWN-163-07)"},
]}
PF192_ID = re.compile(r"PF192-P\d{2}")
FX170_ID = re.compile(r"FX170-[a-z0-9_]+")
PF_CAMPAIGN = re.compile(r"PF\d{3}")
REQUIRED_R_V170 = ("lavaan", "semTools", "pbivnorm", "quadprog")      # OWN-170-05
R_LOCKS = [ROOT / "r" / "packages.lock.json", ROOT / "r" / "packages_v160_additions.lock.json",
           ROOT / "r" / "packages_v170_additions.lock.json"]
NOTICES_V170 = ("lavaan 0.7-4", "pbivnorm", "quadprog", "semTools", "GPL")
PY_LICENSES = {"pandas": "BSD-3-Clause", "numpy": "BSD-3-Clause", "scipy": "BSD-3-Clause", "pyarrow": "Apache-2.0",
               "PySide6": "LGPL-3.0", "pyreadstat": "Apache-2.0 / MIT (ReadStat)", "openpyxl": "MIT",
               "python-docx": "MIT", "pyinstaller": "GPL-2.0 with bootloader exception (build tool)",
               "python": "PSF-2.0"}
EXEC_SUFFIX = (".exe", ".dll", ".pyd")
ASSET_KEYS = ("portable", "source", "kit", "ata_kit", "runner", "owner_bundle")
OWNER_BUNDLE_NAME = re.compile(r"SX170OB[A-Za-z0-9._-]*\.zip")
PLACEHOLDER_USERS = ("public", "default", "default user", "all users", "<user>", "<name>", "%username%", "username",
                     "user", "runneradmin", "<owner>",
                     "redacted-user")   # freeze (integrator 2026-12-25): the evidence sanitizer's own user token
NEUTRAL_HOSTS = (b"REDACTED-HOST", b"REDACTED-COMPUTER")   # gate neutral + the evidence sanitizer's own host token (exact)
# freeze (integrator 2026-12-25): reviewed residuals are declared by EXACT member + EXACT value; identity categories
# (the runtime host / user and the identity file's emails / computers / names) can never be declared
ALLOWABLE = ("USER_PATH_ANY", "HOSTNAME_ATTR", "PROBE")


def load_allow(path) -> list[tuple[str, str, str]]:
    """`CATEGORY|<exact member>|<exact value>` lines (CATEGORY in ALLOWABLE; a value starting with '"' is a JSON string,
    for values holding line breaks or '|'); anything else refuses."""
    if not path:
        return []
    out = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        parts = ln.split("|", 2)
        if len(parts) != 3 or not all(x.strip() for x in parts):
            raise Refusal(f"allow line is not CATEGORY|member|value: {ln[:80]!r}")
        if parts[0] not in ALLOWABLE:
            raise Refusal(f"allow line category {parts[0]!r} cannot be declared (identity categories never)")
        val = parts[2]
        if val.startswith('"'):                               # a value with control characters / '|': a JSON string
            try:
                val = json.loads(val)
            except ValueError:
                raise Refusal(f"allow line value is not a JSON string: {ln[:80]!r}")
        out.append((parts[0], parts[1], val))
    return out


def names(v: str) -> dict:
    n = M.names(v)
    return {k: n[k] for k in ("portable", "source", "kit", "ata_kit", "runner", "evidence")}


# ------------------------------------------------------------------------------------------------- spec / inputs
def load_spec(p: Path) -> dict:
    try:
        s = json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refusal("spec unreadable")
    if s.get("version") != VERSION:
        raise Refusal(f"spec version {s.get('version')!r}: this tool assembles {VERSION} only")
    if not re.fullmatch(r"[0-9a-f]{40}", s.get("commit") or ""):
        raise Refusal("spec commit: the full 40-hex build commit is required")
    miss = [k for k in ("portable", "source", "kit", "ata_kit", "runner") if k not in (s.get("inputs") or {})]
    if miss:
        raise Refusal(f"spec inputs missing: {miss}")
    extra = sorted(set(s["inputs"]) - set(ASSET_KEYS))
    if extra:
        raise Refusal(f"spec inputs not allowed: {extra}")
    for k in ("qualified_manifest", "evidence_dir", "identity_file"):
        if not s.get(k):
            raise Refusal(f"spec {k} missing")
    return s


def checked(entry: dict, what: str) -> Path:
    """path of an input whose bytes equal the spec's expected SHA-256."""
    if not isinstance(entry, dict) or not entry.get("path") or not re.fullmatch(r"[0-9a-f]{64}", entry.get("sha256") or ""):
        raise Refusal(f"{what}: path and expected sha256 required")
    p = Path(entry["path"])
    if not p.is_file():
        raise Refusal(f"{what}: missing input")
    got = sha_file(p)
    if got != entry["sha256"]:
        raise Refusal(f"{what}: SHA-256 differs from the spec (input {got[:12]}..., expected {entry['sha256'][:12]}...)")
    return p


def asset_name(key: str, entry: dict, nm: dict) -> str:
    if key == "owner_bundle":
        n = entry.get("name") or Path(entry["path"]).name
        if not OWNER_BUNDLE_NAME.fullmatch(n):
            raise Refusal("owner_bundle: the asset name must be SX170OB*.zip")
        return n
    if entry.get("name") not in (None, nm[key]):
        raise Refusal(f"{key}: asset name must be {nm[key]}")
    return nm[key]


def check_portable(p: Path, version: str, commit: str) -> dict:
    with zipfile.ZipFile(p) as z:
        bj = [n for n in z.namelist() if n.endswith("_internal/statexplore/_build.json")]
        if len(bj) != 1:
            raise Refusal("portable ZIP: exactly one _internal/statexplore/_build.json expected")
        try:
            b = json.loads(z.read(bj[0]))
        except ValueError:
            raise Refusal("portable ZIP: _build.json unreadable")
    if b.get("version") != version or b.get("commit") != commit or b.get("clean") is not True or b.get("candidate") is not None:
        raise Refusal("portable ZIP: _build.json is not the clean build of this version / commit (candidate null)")
    return b


# ------------------------------------------------------------------------------------------------- manifests
def _desc(text: str) -> dict:
    out, key = {}, None
    for ln in text.splitlines():
        if ln[:1] in (" ", "\t") and key:
            out[key] += " " + ln.strip()
        elif ":" in ln:
            key, _s, v = ln.partition(":")
            key = key.strip(); out[key] = v.strip()
    return out


def portable_manifests(p: Path, build: dict, locks: list[Path], ledgers: Path) -> dict:
    with zipfile.ZipFile(p) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        exe = sorted((i.filename, i.file_size, sha(z.read(i))) for i in infos if i.filename.lower().endswith(EXEC_SUFFIX))
        descs, base_descs, bundle_lock, notices = {}, {}, None, None
        for i in infos:
            parts = i.filename.split("/")
            if len(parts) == 4 and parts[1] == "rlib" and parts[3] == "DESCRIPTION":
                d = _desc(z.read(i).decode("utf-8", "replace"))
                descs[d.get("Package", parts[2])] = d
            elif len(parts) == 5 and parts[1] == "R" and parts[2] == "library" and parts[4] == "DESCRIPTION":
                # freeze fix (first real portable): base and recommended packages of the historical lock live in the
                # bundled R's own library (R/library), not in rlib; rlib wins when a package is in both
                d = _desc(z.read(i).decode("utf-8", "replace"))
                base_descs[d.get("Package", parts[3])] = d
            elif len(parts) == 3 and parts[1] == "rlib" and parts[2] == "packages.lock.json":
                bundle_lock = json.loads(z.read(i))
            elif len(parts) == 2 and parts[1] == "THIRD-PARTY-NOTICES.md":
                notices = z.read(i)
    descs = {**base_descs, **descs}
    if not exe:
        raise Refusal("portable ZIP: no executable member")
    if bundle_lock is None:
        raise Refusal("portable ZIP: rlib/packages.lock.json missing")
    repo_notices = (ROOT / "THIRD-PARTY-NOTICES.md").read_bytes()
    if notices is None or notices.replace(b"\r\n", b"\n") != repo_notices.replace(b"\r\n", b"\n"):
        raise Refusal("portable ZIP: THIRD-PARTY-NOTICES.md missing or not the repository file")
    row = [ln for ln in repo_notices.decode("utf-8").splitlines() if all(t in ln for t in NOTICES_V170)]
    if not row:
        raise Refusal("THIRD-PARTY-NOTICES.md: the v1.7.0 lavaan / pbivnorm / quadprog / semTools GPL row is missing")
    bl = bundle_lock.get("packages") or {}
    rows, lock_meta = [], []
    for lp in locks:
        lk = json.loads(Path(lp).read_text(encoding="utf-8"))
        lock_meta.append({"lock": Path(lp).name, "sha256": sha_file(Path(lp)), "packages": len(lk.get("packages", {}))})
        for pkg, ver in lk.get("packages", {}).items():
            if pkg not in descs:
                raise Refusal(f"dependencies: {pkg} ({Path(lp).name}) is not in the portable rlib")
            if descs[pkg].get("Version") != ver or bl.get(pkg) != ver:
                raise Refusal(f"dependencies: {pkg} version differs from {Path(lp).name}")
            lic = (lk.get("license") or {}).get(pkg)
            if lic is not None and descs[pkg].get("License") != lic:
                raise Refusal(f"dependencies: {pkg} license differs from {Path(lp).name}")
    v170 = json.loads(R_LOCKS[2].read_text(encoding="utf-8"))
    for pkg in REQUIRED_R_V170:
        d = descs.get(pkg)
        if d is None:
            raise Refusal(f"dependencies: required v1.7.0 package {pkg} is not in the portable rlib")
        if d.get("Version") != v170["packages"][pkg] or d.get("License") != v170["license"][pkg]:
            raise Refusal(f"dependencies: {pkg} version / license differs from r/packages_v170_additions.lock.json")
    for pkg, d in sorted(descs.items()):
        if bl.get(pkg) != d.get("Version"):
            raise Refusal(f"dependencies: {pkg} DESCRIPTION version differs from the bundle lock")
        rows.append(["R", pkg, d.get("Version", ""), d.get("License", ""),
                     "OWN-170-05 v1.7.0 addition" if pkg in REQUIRED_R_V170 else "bundled R library"])
    pk = dict(build.get("packages") or {})
    rows.append(["Python", "python", build.get("python") or "", PY_LICENSES["python"], "runtime"])
    for name, ver in sorted(pk.items()):
        rows.append(["Python", name, ver or "", PY_LICENSES.get(name, "see the package"), "_build.json"])
    rows.append(["R", "R", bundle_lock.get("R", ""), "GPL-2 | GPL-3", "bundled R"])
    with open(ledgers / "EXECUTABLE_MANIFEST.csv", "w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["member", "bytes", "sha256"]); w.writerows(exe)
    with open(ledgers / "DEPENDENCIES_LICENSES.csv", "w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["ecosystem", "package", "version", "license", "basis"])
        w.writerows(sorted(rows))
    rt = {"build_json": build, "r": bundle_lock.get("R"), "r_packages": len(descs), "repository_locks": lock_meta,
          "bundle_lock_sha256": sha(json.dumps(bundle_lock, sort_keys=True).encode()), "members": len(infos),
          "executables": len(exe), "python_packages": pk, "v170_additions": {p: v170["packages"][p] for p in REQUIRED_R_V170}}
    (ledgers / "RUNTIME_MANIFEST.json").write_bytes((json.dumps(rt, indent=1, sort_keys=True) + "\n").encode())
    return {"executables": len(exe), "r_packages": len(descs), "dependency_rows": len(rows)}


# ------------------------------------------------------------------------------------------------- permanent fixtures
def pf_pins_committed() -> dict:
    got = {}
    for f in PF_PIN_FILES:
        got.update(M.read_sums(ROOT / "tools" / "pf019" / f))
    if got != PF_PRESERVED:
        raise Refusal("PF pins: tools/pf019/expected_*.sha256 differ from the preserved v0.19.0 / v0.19.1 pins")
    return got


def new_fixture_ids() -> list[dict]:
    out = []
    for d in ("inputs", "inputs_oracle"):
        for p in sorted((ROOT / "tests" / "fixtures" / "v170" / d).glob("*.csv")):
            out.append({"id": f"FX170-{p.stem.lower()}" + ("" if d == "inputs" else "_oracle"),
                        "file": f"tests/fixtures/v170/{d}/{p.name}", "sha256": sha_file(p)})
    return out


def pf_campaign_ids() -> set:
    return {k.split("_", 1)[0] for k in json.loads((ROOT / "tools/pf019/campaign_specs_v0190.json").read_text(encoding="utf-8"))["campaigns"]}


def check_ids(pending: dict, fixtures: list[dict], campaigns: set) -> None:
    if pending.get("version") != "0.19.2":
        raise Refusal("pf_pending: the tracked pending PF version is 0.19.2")
    ids = [i.get("id") for i in pending.get("items") or []]
    if not ids:
        raise Refusal("pf_pending: no tracked item")
    fx = [f["id"] for f in fixtures]
    for i in ids:
        if not PF192_ID.fullmatch(i or ""):
            raise Refusal(f"pf_pending: id {i!r} is not PF192-P##")
    for i in fx:
        if not FX170_ID.fullmatch(i):
            raise Refusal(f"new fixture id {i!r} is not FX170-<name>")
    dup = sorted({i for i in ids + fx if (ids + fx).count(i) > 1})
    if dup:
        raise Refusal(f"id collision: {dup}")
    clash = sorted(i for i in ids + fx if PF_CAMPAIGN.fullmatch(i[:5]) and i[:5] in campaigns)
    if clash:
        raise Refusal(f"id collides with a PF campaign id: {clash}")


def pf_step(spec: dict, stage: Path, ledgers: Path) -> list[tuple[str, str]]:
    pins = pf_pins_committed()
    attached, rec = [], {}
    for ver, d in sorted((spec.get("pf") or {}).items()):
        if ver not in ("v0.19.0", "v0.19.1"):
            raise Refusal(f"pf {ver}: only v0.19.0 / v0.19.1 are preserved inputs (v0.19.2 is PENDING, not an input)")
        for kind, e in sorted(d.items()):
            n = f"StatExplore_Permanent_Fixtures_{ver}" + (".zip" if kind == "private" else ".public-1.zip")
            if kind not in ("private", "public"):
                raise Refusal(f"pf {ver}: unknown kind {kind}")
            p = checked(e, f"pf {ver} {kind}")
            if sha_file(p) != pins[n]:
                raise Refusal(f"pf {n}: bytes differ from the preserved pin (a replacement is refused)")
            rec[n] = {"sha256": pins[n], "verified": True}
            if kind == "public" and spec.get("attach_pf_public"):
                shutil.copyfile(p, stage / n)
                if sha_file(stage / n) != pins[n]:
                    raise Refusal(f"pf {n}: copy not byte-identical")
                attached.append((n, "preserved PF (pinned bytes, not rebuilt)"))
    for n, h in pins.items():
        rec.setdefault(n, {"sha256": h, "verified": False, "note": "not supplied: referenced by pin (published earlier)"})
    for p in spec.get("inputs", {}).values():
        if "0.19.2" in Path(p.get("path", "")).name or "v0192" in Path(p.get("path", "")).name:
            raise Refusal("an input looks like a PF v0.19.2 archive: v0.19.2 is tracked as PENDING only")
    pending = spec.get("pf_pending") or PF_PENDING_DEFAULT
    fx = new_fixture_ids()
    check_ids(pending, fx, pf_campaign_ids())
    (ledgers / "PF_PRESERVED.json").write_bytes((json.dumps(rec, indent=1, sort_keys=True) + "\n").encode())
    pend = {"version": "0.19.2", "status": "PENDING", "archive": None, "basis": "OWN-163-07: cumulative PF v0.19.2 built "
            "after finalization; historical fixtures preserved; verified before any replacement",
            "items": [dict(i, status="PENDING") for i in pending["items"]]}
    (ledgers / "PF_v0.19.2_PENDING.json").write_bytes((json.dumps(pend, indent=1, sort_keys=True) + "\n").encode())
    with open(ledgers / "NEW_FIXTURES_v1.7.0.csv", "w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["id", "file", "sha256"])
        w.writerows([[x["id"], x["file"], x["sha256"]] for x in fx])
    return attached


# ------------------------------------------------------------------------------------------------- privacy gate
USER_ANY = re.compile(rb"(?i)(?:[a-z]:(?:\\{1,2}|/)users(?:\\{1,2}|/)|/home/)([^\\/\"'<>\s:*?|]{2,40})")


class V170Scanner(HG.GateScanner):
    """host_gate scanner + any non-placeholder user path + SQLite projects opened cell by cell; every non-identity hit
    carries its exact matched value (USER_PATH_ANY user segment, HOSTNAME_ATTR value, PROBE value)."""
    descend = True
    probe_values: dict = {}

    def _search(self, data: bytes, where: str, member_sha: str, layer: str) -> None:
        for cat, plist in self.cats.items():                  # identity + probe categories (never value-declared
            for pats in plist:                                # except PROBE, by exact member + value)
                for enc, pat in pats.items():
                    found = pat.findall(data)
                    if found:
                        h = {"category": cat, "member": where, "member_sha256": member_sha, "layer": layer,
                             "encoding": enc, "count": len(found)}
                        if cat == "PROBE":
                            h["value"] = self.probe_values[id(pats)]
                        self.hits.append(h)
        vals: dict[str, int] = {}
        for m in HG.ATTR.finditer(data):                      # hostname= attributes: every non-neutral value
            if m.group(1) not in NEUTRAL_HOSTS:
                v = m.group(1).decode("latin-1")
                vals[v] = vals.get(v, 0) + 1
        for v, c in sorted(vals.items()):
            self.hits.append({"category": "HOSTNAME_ATTR", "member": where, "member_sha256": member_sha, "layer": layer,
                              "encoding": "utf8", "count": c, "value": v})
        for pat in HG.ATTR16:
            if pat.search(data):
                self.hits.append({"category": "HOSTNAME_ATTR", "member": where, "member_sha256": member_sha,
                                  "layer": layer, "encoding": "utf16", "count": len(pat.findall(data)), "value": "<utf16>"})
        users: dict[str, int] = {}
        texts = [data]
        if b"\x00" in data:                                   # UTF-16 forms, both byte alignments
            texts += [c.decode("utf-16-le", errors="ignore").encode("utf-8", errors="ignore") for c in (data, data[1:])]
        for t in texts:
            for m in USER_ANY.finditer(t):
                u = m.group(1).decode("latin-1")
                if u.strip().lower() not in PLACEHOLDER_USERS:
                    users[u] = users.get(u, 0) + 1
        for u, c in sorted(users.items()):
            self.hits.append({"category": "USER_PATH_ANY", "member": where, "member_sha256": member_sha, "layer": layer,
                              "encoding": "utf8/utf16", "count": c, "value": u})

    def dispatch(self, data: bytes, where: str) -> None:
        if not self.descend:
            self.leaf(data, where)
            return
        if data[:16] == b"SQLite format 3\x00":
            self.leaf(data, where)                  # raw pages (free pages / old rows)
            self.sqlite_cells(data, where)
            return
        super().dispatch(data, where)

    def sqlite_cells(self, data: bytes, where: str) -> None:
        fd, tmp = tempfile.mkstemp(suffix=".sxp")
        try:
            os.write(fd, data); os.close(fd)
            con = sqlite3.connect(f"file:{tmp}?mode=ro", uri=True)
            try:
                tabs = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
                for t in tabs:
                    for k, row in enumerate(con.execute(f'select * from "{t}"')):
                        for c, v in enumerate(row):
                            if isinstance(v, str):
                                v = v.encode("utf-8")
                            if isinstance(v, (bytes, memoryview)) and len(v):
                                self.dispatch(bytes(v), f"{where}!sqlite:{t}[{k}][{c}]")
            finally:
                con.close()
        except sqlite3.DatabaseError:
            self.hits.append({"category": "UNREADABLE_PROJECT", "member": where, "member_sha256": sha(data),
                              "layer": "sqlite", "encoding": "-", "count": 1})
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def categories(identity: dict) -> dict:
    host, user, prof = HG.runtime_identity()
    if not host:
        raise Refusal("privacy gate: no host name in the runtime environment (fail closed)")
    cats = HG.categories(host, user, prof, identity)
    cats["NAME"] = [HG._forms(HG._ci(n)) for n in identity.get("names", []) if n and len(n) >= 3]
    real = [x.lower() for x in [host, user, *identity.get("emails", []), *identity.get("computers", []),
                                *identity.get("names", []), *identity.get("users", [])] if x]
    probes = list(identity.get("probes", []))
    for pr in probes:                                         # a probe must never equal or contain a real identity
        if not pr or any(r in pr.lower() or pr.lower() in r for r in real):
            raise Refusal("identity file: a probe equals or contains a real identity value")
    cats["PROBE"] = [HG._forms(HG._ci(pr)) for pr in probes]
    cats["_probe_values"] = probes
    return cats


def descending_gate(items, cats, allow, descend: bool = True) -> dict:
    hits, per = [], []
    probe_values = cats.get("_probe_values", [])
    cats = {k: v for k, v in cats.items() if not k.startswith("_")}
    for label, data in items:
        sc = V170Scanner(cats)
        sc.probe_values = {id(p): v for p, v in zip(cats.get("PROBE", []), probe_values)}
        sc.descend = descend
        sc.declared_values, sc.declared_used = frozenset(), {}
        sc.dispatch(data, label)
        per.append({"asset": label, "sha256": sha(data), "hits": len(sc.hits), "leaf_members": sc.counts["leaf_members"]})
        hits += sc.hits
    allowed, used = [], set()
    for h in hits:                                            # exact category + member + value; identity never
        rule = (h["category"], h["member"], h.get("value"))
        if h["category"] in ALLOWABLE and rule in set(allow):
            used.add(rule); allowed.append(h)
    unexpected = [h for h in hits if h not in allowed]
    unused = ["|".join(r) for r in allow if r not in used]
    return {"gate": f"v170-descending-{BUILDER_VERSION}", "verdict": "FAIL" if unexpected or unused else "PASS",
            "per_asset": per, "categories_searched": sorted(cats) + ["HOSTNAME_ATTR", "USER_PATH_ANY"],
            "hits": unexpected, "allowed_hits": allowed, "allow_unused": unused}


def self_test() -> None:
    """positive controls of the descending gate (synthetic identifiers); a failing control refuses the run."""
    cats = HG.categories("Probe-Host7", "Probeuser", "C:\\Users\\Probeuser", {"emails": ["probe.person@example.invalid"]})
    cats["NAME"] = [HG._forms(HG._ci("Probe Ownername"))]
    inner = _zbytes({"deep/notes.txt": b"x C:\\Users\\somebody9\\Desktop y"})
    db = _sqlite_bytes(_zbytes({"r.txt": b"Probe Ownername"}))
    cases = [("nested zip any user path", _zbytes({"a/inner.zip": inner}), {"USER_PATH_ANY"}),
             ("sxp with zip cell", db, {"NAME"}), ("placeholder", b"C:\\Users\\Public\\x /home/<user>/x", set()),
             ("email", _zbytes({"m.txt": b"PROBE.person@example.invalid"}), {"EMAIL"})]
    for name, data, want in cases:
        got = {h["category"] for h in descending_gate([(name, data)], cats, [])["hits"]}
        if got != want:
            raise Refusal(f"privacy gate self-test failed ({name}: {sorted(got)} != {sorted(want)})")
    if HG.self_test() != 0:
        raise Refusal("host_gate self-test failed")


def _zbytes(members: dict) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in members.items():
            z.writestr(zipfile.ZipInfo(k, date_time=(2026, 1, 1, 0, 0, 0)), v, compress_type=zipfile.ZIP_DEFLATED)
    return b.getvalue()


def _sqlite_bytes(blob: bytes) -> bytes:
    fd, tmp = tempfile.mkstemp(suffix=".sxp"); os.close(fd)
    try:
        con = sqlite3.connect(tmp)
        con.execute("create table t (b blob)"); con.execute("insert into t values (?)", (blob,)); con.commit(); con.close()
        return Path(tmp).read_bytes()
    finally:
        os.unlink(tmp)


# ------------------------------------------------------------------------------------------------- assemble
def assemble(spec: dict, out: Path) -> dict:
    v, commit = spec["version"], spec["commit"]
    nm = names(v)
    stage, ledgers = out / ".staging", out / "ledgers"
    stage.mkdir(parents=True); ledgers.mkdir()
    work = Path(tempfile.mkdtemp(prefix="mkrel170_", dir=out))
    table: list[dict] = []

    def add(n: str, source: str):
        p = stage / n
        table.append({"asset": n, "size": p.stat().st_size, "sha256": sha_file(p), "source": source})

    qm = checked(spec["qualified_manifest"], "qualified manifest")
    pinned = M.read_sums(qm)
    for key in ASSET_KEYS:
        e = spec["inputs"].get(key)
        if e is None:
            continue
        n = asset_name(key, e, nm)
        src = checked(e, key)
        if pinned.get(n) != e["sha256"]:
            raise Refusal(f"{n}: not in the qualified manifest or its SHA-256 differs")
        M.copy_qualified(src, stage / n, pinned, n)
        add(n, "copied-qualified")
    M.check_source_zip(stage / nm["source"], v, commit)
    build = check_portable(stage / nm["portable"], v, commit)
    locks = [Path(x) for x in spec.get("r_locks") or R_LOCKS]
    man = portable_manifests(stage / nm["portable"], build, locks, ledgers)
    for n, src in pf_step(spec, stage, ledgers):
        add(n, src)
    cited = M.cited_paths([Path(x) for x in spec.get("records") or []], Path(spec["cited_list"]) if spec.get("cited_list") else None)
    if not cited and not spec.get("allow_no_citations"):
        raise Refusal("no cited evidence paths found in the records (set allow_no_citations to accept)")
    ev = M.build_evidence(Path(spec["evidence_dir"]), stage / nm["evidence"], v, M.epoch_tuple(spec.get("epoch", M.DEFAULT_EPOCH)),
                          cited, ledgers)
    add(nm["evidence"], "built-deterministic")
    if len({r["asset"] for r in table}) != len(table):
        raise Refusal("duplicate asset name")
    published = sorted(stage / r["asset"] for r in table)
    if {p.name for p in stage.iterdir()} != {p.name for p in published}:
        raise Refusal("staging folder holds files outside the published set")
    identity_p = Path(spec["identity_file"])
    try:
        identity = json.loads(identity_p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refusal("identity file unreadable")
    report = M.run_gate(identity_p, published, work, ledgers)            # withheld-folder token (v1.6.0 gate)
    opaque = M.scan_opaque(identity_p, report, published, int(spec.get("opaque_declared", 0)))
    self_test()
    items = [(p.name, p.read_bytes()) for p in published] + \
            [("ledgers/" + p.name, p.read_bytes()) for p in sorted(ledgers.iterdir()) if p.is_file()]
    rep = descending_gate(items, categories(identity), load_allow(spec.get("allow")))
    (ledgers / "PRIVACY_GATE_V170_REPORT.json").write_bytes((json.dumps(rep, indent=1, sort_keys=True) + "\n").encode())
    if rep["verdict"] != "PASS":
        raise Refusal(f"privacy gate: {len(rep['hits'])} hit row(s) "
                      f"({sorted({h['category'] for h in rep['hits']})}) in {sorted({h['member'].split('!')[0] for h in rep['hits']})}; "
                      f"{len(rep['allow_unused'])} unused allow line(s)")
    meta = {"version": v, "commit": commit, "builder": BUILDER_VERSION, "epoch": list(M.epoch_tuple(spec.get("epoch", M.DEFAULT_EPOCH))),
            "not_built_here": "no build, tag or publication: every application archive is a qualified input copied byte-for-byte",
            "manifests": man, "evidence": ev, "identifier_gate": {"verdict": report["verdict"], "gate": report["gate"], "opaque": opaque},
            "privacy_gate_v170": rep["verdict"], "assets": sorted(table, key=lambda r: r["asset"])}
    return {"stage": stage, "ledgers": ledgers, "work": work, "meta": meta, "table": table}


def build(spec_path: Path, out: Path | None, check: bool = False) -> dict:
    spec = load_spec(spec_path)
    if check:
        scratch = Path(tempfile.mkdtemp(prefix="mkrel170chk_"))
        out = scratch / "o"
    elif out is None:
        raise Refusal("--out required (or --check)")
    elif Path(out).exists():
        raise Refusal("output folder exists (verify before replacing anything: an existing output is never written over)")
    out = Path(out)
    try:
        r = assemble(spec, out)
        shutil.rmtree(r["work"], ignore_errors=True)
        if check:
            return {"check": True, "assets": len(r["table"]), "verdict": "PASS"}
        assets = out / "assets"
        r["stage"].rename(assets)
        sums = "".join(f"{t['sha256']}  {t['asset']}\n" for t in sorted(r["table"], key=lambda t: t["asset"]))
        (assets / "SHA256SUMS.txt").write_bytes(sums.encode("ascii"))
        lg = r["ledgers"]
        (out / "LEDGERS_SHA256SUMS.txt").write_bytes("".join(
            f"{sha_file(p)}  ledgers/{p.name}\n" for p in sorted(lg.iterdir()) if p.is_file()).encode("ascii"))
        (out / "RELEASE_MANIFEST.json").write_bytes((json.dumps(r["meta"], indent=1, sort_keys=True) + "\n").encode())
        return {"check": False, "assets": len(r["table"]), "verdict": "PASS"}
    except BaseException:
        shutil.rmtree(out, ignore_errors=True)
        raise
    finally:
        if check:
            shutil.rmtree(out.parent, ignore_errors=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        r = build(Path(a.spec), Path(a.out) if a.out else None, a.check)
    except Refusal as e:
        print(f"REFUSED: {e}")
        return 1
    print(f"{'CHECK ' if r['check'] else ''}OK: {r['assets']} assets, privacy gates PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
