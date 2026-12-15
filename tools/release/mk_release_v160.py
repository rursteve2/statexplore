"""Release asset builder for StatExplore v1.6.0 with the identifier gate wired in (OWN-160-01 / -13 / -14, protocol 11).

    python -I tools/release/mk_release_v160.py --version 1.6.0 --commit <40-hex build commit>
        --qualified-manifest <SHA256SUMS of the qualified inputs>
        --portable <StatExplore-1.6.0-portable.zip> --source <statexplore-1.6.0-source.zip>
        --kit <StatExplore-1.6.0-Acceptance-Kit.zip> --ata-kit <StatExplore-1.6.0-ATA-Pilot-Kit.zip>
        --runner <runner .zip (qualified) | runner folder (built here)> --pf-private <PF v0.18.0 private .zip>
        --evidence-dir <folder> --records <record file> [...] [--cited-list <file>]
        --derivatives-dir <INT-151-11 derivatives> [--derivatives-pins <SUMS>] [--derivatives-doc <md>]
        --identity-file <private json> [--private-ids <file>] [--epoch 2026-01-01] [--opaque-declared N]
        [--dry-run] --out <empty output folder>
    python -I tools/release/mk_release_v160.py --synthetic-dry-run <scratch folder>

What it does (fail closed at every step; any refusal exits 1 and leaves no `assets/` folder):
1. copies the already-qualified ZIPs (portable, source, Acceptance Kit, ATA Pilot Kit, runner ZIP) BYTE-FOR-BYTE and
   checks the SHA-256 of source and copy against the qualified manifest (protocol 11: same exact candidate bytes, no
   rebuild / repack); the source ZIP's comment must be the build commit and every member must sit under
   `statexplore-<version>/`. The PF private parent must be listed in the qualified manifest too (it is never published);
2. builds only what is new, deterministically (sorted members, fixed timestamp `--epoch`, fixed attributes,
   create_system 3, deflate level 9, stored nested ZIPs): the Evidence ZIP (after checking that every `evidence/...`
   path cited by the records is a member; an inner `SHA256SUMS_EVIDENCE.txt` lists every member), the runner ZIP when
   a folder is given, and the PF v0.18.0 public derivative via `tools/make_public_fixtures.py` (member-preserving,
   e-mail identifiers -> equal-length placeholders) with an exact changed-member ledger verified independently;
3. attaches the INT-151-11 derivatives (OWN-160-13) as-is after checking each SHA-256 against the derivatives folder
   SUMS, the committed SUMS under docs/v1.6.0/closeout/privacy/ledgers/ and the table of PRIVACY_DERIVATIVES.md;
4. runs `tools/v160_closeout/identifier_gate.py --self-test` (positive control; must pass) and then the gate with
   `--identity-file <private> --list <every asset to publish>` and NO `--expect-residual`; anything but exit 0 refuses.
   Opaque compressed members (Parquet) the gate cannot read are decoded with pyarrow when it is importable and scanned
   with the same scanner; the remaining undecoded count must equal `--opaque-declared` (default 0);
5. only then writes `assets/` (the published set + SHA256SUMS.txt), RELEASE_MANIFEST.json, RELEASE_BODY_DRAFT.md and
   ledgers/ (masked gate report, PF ledger and verification, evidence member manifest, derivative checks).

The identity file is read by the gate (and here for its e-mail list and the opaque-member scan); its content is never
printed, copied or written; its path is not recorded. Re-running with the same inputs gives byte-identical outputs.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import importlib.util
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
import zlib
from pathlib import Path, PurePosixPath

BUILDER_VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "tools" / "v160_closeout" / "identifier_gate.py"
PF_TOOL = ROOT / "tools" / "make_public_fixtures.py"
PRIV_DOCS = ROOT / "docs" / "v1.6.0" / "closeout" / "privacy"
DEFAULT_EPOCH = "2026-01-01"
PF_COMPLETE_MANIFEST = "SHA256SUMS_v0180.txt"
RUNNER_SKIP = {"Results", "Q1", "Q2", "Perf", "OfflineRuns", "__pycache__", ".venv", "W", "work", "Inputs"}
CITE = re.compile(r"(?<![A-Za-z0-9_./-])evidence/([A-Za-z0-9_.\-/!]*)")
HEX64 = re.compile(r"[0-9a-f]{64}")


class Refusal(Exception):
    """A fail-closed stop; the message never contains identity strings."""


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def names(v: str) -> dict[str, str]:
    """Published asset names of one version."""
    return {"portable": f"StatExplore-{v}-portable.zip", "source": f"statexplore-{v}-source.zip",
            "kit": f"StatExplore-{v}-Acceptance-Kit.zip", "ata_kit": f"StatExplore-{v}-ATA-Pilot-Kit.zip",
            "runner": f"StatExplore-{v}-Qualification-Runner.zip", "evidence": f"StatExplore-{v}-Evidence.zip",
            "pf_public": "StatExplore_Permanent_Fixtures_v0.18.0.public-1.zip"}


def read_sums(p: Path) -> dict[str, str]:
    """`<sha>  <name>` lines (LF or CRLF, `*name` binary marker accepted); duplicates or junk refuse."""
    if not p.is_file():
        raise Refusal(f"missing hash list {p.name}")
    out: dict[str, str] = {}
    for ln in p.read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        parts = ln.split(None, 1)
        if len(parts) != 2 or not HEX64.fullmatch(parts[0].lower()):
            raise Refusal(f"{p.name}: malformed line")
        name = parts[1].lstrip("*").strip()
        if name in out:
            raise Refusal(f"{p.name}: {name} listed twice")
        out[name] = parts[0].lower()
    return out


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --------------------------------------------------------------------------------------------- deterministic ZIPs
def epoch_tuple(s: str) -> tuple:
    try:
        d = dt.datetime.fromisoformat(s)
    except ValueError:
        raise Refusal("--epoch: ISO date or date-time expected")
    if d.year < 1980:
        raise Refusal("--epoch: ZIP timestamps start in 1980")
    return (d.year, d.month, d.day, d.hour, d.minute, d.second - d.second % 2)


def det_info(name: str, epoch: tuple, data: bytes) -> zipfile.ZipInfo:
    zi = zipfile.ZipInfo(name, date_time=epoch)
    zi.create_system = 3                      # fixed: not the host OS
    zi.external_attr = 0o100644 << 16         # regular file, rw-r--r--
    zi.compress_type = zipfile.ZIP_STORED if data[:4] == b"PK\x03\x04" else zipfile.ZIP_DEFLATED
    return zi


def det_zip(out: Path, members: list[tuple[str, bytes]], epoch: tuple) -> None:
    """Members in the given (sorted) order, fixed metadata, no archive comment."""
    with zipfile.ZipFile(out, "x") as z:
        for name, data in members:
            zi = det_info(name, epoch, data)
            z.writestr(zi, data, compress_type=zi.compress_type,
                       compresslevel=9 if zi.compress_type == zipfile.ZIP_DEFLATED else None)


def folder_members(folder: Path, root: str, skip: set[str] = frozenset()) -> list[tuple[str, Path]]:
    if not folder.is_dir():
        raise Refusal(f"missing folder {folder.name}")
    out = []
    for p in folder.rglob("*"):
        rel = p.relative_to(folder)
        if set(rel.parts) & skip or p.suffix == ".pyc":
            continue
        if p.is_symlink():
            raise Refusal(f"{folder.name}: symbolic link {rel.as_posix()} (refused)")
        if p.is_file():
            out.append((f"{root}/{rel.as_posix()}", p))
    if not out:
        raise Refusal(f"{folder.name}: no files")
    return sorted(out)


# --------------------------------------------------------------------------------------------- steps
def copy_qualified(src: Path, dst: Path, pinned: dict[str, str], asset: str) -> str:
    if not src.is_file():
        raise Refusal(f"missing input for {asset}")
    want = pinned.get(asset)
    if want is None:
        raise Refusal(f"{asset} is not in the qualified manifest")
    got = sha_file(src)
    if got != want:
        raise Refusal(f"{asset}: SHA-256 differs from the qualified manifest (input {got[:12]}..., qualified "
                      f"{want[:12]}...)")
    shutil.copyfile(src, dst)
    if sha_file(dst) != want:
        raise Refusal(f"{asset}: the copy is not byte-identical")
    return want


def check_source_zip(p: Path, version: str, commit: str) -> None:
    with zipfile.ZipFile(p) as z:
        if z.comment.decode("ascii", "replace") != commit:
            raise Refusal("source ZIP: the archive comment is not the build commit")
        bad = [n for n in z.namelist() if not n.startswith(f"statexplore-{version}/")]
        if bad:
            raise Refusal(f"source ZIP: {len(bad)} member(s) outside statexplore-{version}/")


def cited_paths(records: list[Path], cited_list: Path | None) -> list[str]:
    out = set()
    for r in records:
        if not r.is_file():
            raise Refusal(f"missing record file {r.name}")
        for m in CITE.finditer(r.read_text(encoding="utf-8", errors="replace")):
            out.add(m.group(1).rstrip(".,;:)"))
    if cited_list is not None:
        if not cited_list.is_file():
            raise Refusal("missing cited-path list")
        for ln in cited_list.read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if ln and not ln.startswith("#"):
                out.add(ln[len("evidence/"):] if ln.startswith("evidence/") else ln)
    return sorted(out)


def check_cited(cited: list[str], rels: set[str]) -> list[str]:
    """Cited paths that are not members (a path naming a folder needs at least one member under it; the part before
    a `!` names the archive member)."""
    missing = []
    for c in cited:
        c = c.split("!", 1)[0]
        if not c:
            continue
        if c.endswith("/"):
            ok = any(r.startswith(c) for r in rels)
        else:
            ok = c in rels or any(r.startswith(c + "/") for r in rels)
        if not ok:
            missing.append(c)
    return missing


def build_evidence(folder: Path, out: Path, version: str, epoch: tuple, cited: list[str], ledgers: Path) -> dict:
    root = f"StatExplore-{version}-Evidence"
    files = folder_members(folder, root)
    inner = f"{root}/SHA256SUMS_EVIDENCE.txt"
    if any(n == inner for n, _ in files):
        raise Refusal("evidence folder already holds SHA256SUMS_EVIDENCE.txt (reserved)")
    rels = {n[len(root) + 1:] for n, _ in files}
    missing = check_cited(cited, rels)
    if missing:
        raise Refusal(f"{len(missing)} cited evidence path(s) are not members of the evidence ZIP: "
                      + ", ".join("evidence/" + m for m in missing[:20]))
    blobs = [(n, p.read_bytes()) for n, p in files]
    manifest = "".join(f"{sha(b)}  {n[len(root) + 1:]}\n" for n, b in blobs).encode("utf-8")
    members = sorted(blobs + [(inner, manifest)])
    det_zip(out, members, epoch)
    (ledgers / "EVIDENCE_MEMBERS_SHA256.txt").write_bytes(manifest)
    return {"members": len(members), "cited_paths_checked": len(cited)}


def build_runner(folder: Path, out: Path, version: str, epoch: tuple) -> dict:
    root = f"StatExplore-{version}-Qualification-Runner"
    files = folder_members(folder, root, RUNNER_SKIP)
    det_zip(out, [(n, p.read_bytes()) for n, p in files], epoch)
    return {"members": len(files)}


def identity_emails(identity: Path) -> set[bytes]:
    try:
        data = json.loads(identity.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refusal("identity file unreadable")
    return {str(x).encode("utf-8") for x in data.get("emails") or []}


def build_pf_public(private: Path, out: Path, ids: set[bytes], ledgers: Path) -> dict:
    pf = _load(PF_TOOL, "make_public_fixtures")
    for a in ids:
        if not pf.EMAIL.fullmatch(a):
            raise Refusal("private ids: every entry must be an e-mail address")
    priv = private.read_bytes()
    try:
        pub, report, _n = pf.make_public(priv, ids, PF_COMPLETE_MANIFEST)
    except (SystemExit, KeyError, zipfile.BadZipFile) as e:
        raise Refusal(f"PF public derivative: cannot derive ({type(e).__name__})")
    out.write_bytes(pub)
    rows = sorted((path, kind, n, o, d) for path, o, d, n, kind in report)
    pi, pm, _ = pf.read_zip(priv)
    root = pi[0].filename.split("/", 1)[0]
    check = {"private_sha256": sha(priv), "public_sha256": sha(pub)}
    if not report:
        if pub != priv:
            raise Refusal("PF public derivative: no change declared but the bytes differ")
        check.update(verdict="PASS", identical_members=len(pm), changed_members=[],
                     note="no identifier found: the public archive is byte-identical to the private parent")
    else:
        try:
            r = pf.verify(priv, pub, ids or None, PF_COMPLETE_MANIFEST)
        except pf.VerifyError as e:
            raise Refusal(f"PF public derivative: verification failed ({e})")
        # independent exactness: every top-level member not in the ledger is byte-identical, every ledger row changed
        qi, qm, _ = pf.read_zip(pub)
        note, cm = f"{root}/{pf.NOTE}", f"{root}/{PF_COMPLETE_MANIFEST}"
        if set(qm) != set(pm) | {note}:
            raise Refusal("PF public derivative: member set differs from the parent")
        differing = {n for n in pm if pm[n] != qm[n]}
        ledger_top = {p for p, *_ in rows if "!" not in p}
        if differing - {cm} != ledger_top:
            raise Refusal("PF public derivative: the ledger does not list exactly the changed members")
        for p, kind, n, o, d in rows:
            if "!" not in p and (sha(pm[p]) != o or sha(qm[p]) != d):
                raise Refusal(f"PF public derivative: ledger hashes of {p} are wrong")
        if cm in differing:
            rows.append((cm, "complete manifest regenerated (derivative digests + note)", 0, sha(pm[cm]), sha(qm[cm])))
        rows.append((note, "added (derivative note)", 0, "", sha(qm[note])))
        rows.sort()
        check.update(verdict="PASS", identical_members=len(pm) - len(differing),
                     changed_members=sorted(differing), added_members=[note], verify=r)
    check["ledger_rows"] = len(rows)
    with open(ledgers / "PF_v0.18.0_public-1_LEDGER.csv", "w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["member", "change", "replacements", "private_sha256", "public_sha256"])
        w.writerows(rows)
    (ledgers / "PF_v0.18.0_public-1_VERIFY.json").write_bytes(
        (json.dumps(check, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    return {"changed": len(check["changed_members"]), "identical": check["identical_members"]}


def doc_table_hashes(doc: Path) -> dict[str, str]:
    out = {}
    for ln in doc.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*(StatExplore-[^|\s]+\.public-\d+\.zip)\s*\|\s*`([0-9a-f]{64})`", ln)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def check_derivatives(folder: Path, pins: Path, doc: Path | None, expect: int) -> dict[str, str]:
    """name -> sha for the INT-151-11 derivatives; three independent hash sources must agree with the bytes."""
    local = read_sums(folder / "DERIVATIVES_SHA256SUMS.txt")
    committed = read_sums(pins)
    if local != committed:
        raise Refusal("derivatives: the folder SUMS and the committed SUMS differ")
    if doc is not None:
        table = doc_table_hashes(doc)
        if table != committed:
            raise Refusal("derivatives: the PRIVACY_DERIVATIVES.md table and the committed SUMS differ")
    if len(committed) != expect:
        raise Refusal(f"derivatives: {len(committed)} listed, {expect} expected")
    for n, want in committed.items():
        p = folder / n
        if not p.is_file():
            raise Refusal(f"derivatives: missing {n}")
        if sha_file(p) != want:
            raise Refusal(f"derivatives: SHA-256 of {n} differs from the pinned hash")
    return committed


# --------------------------------------------------------------------------------------------- gate
def run_gate(identity: Path, assets: list[Path], work: Path, ledgers: Path) -> dict:
    st = subprocess.run([sys.executable, "-I", str(GATE), "--self-test"], capture_output=True, text=True)
    if st.returncode != 0 or "self-test passed" not in st.stdout:
        raise Refusal("identifier gate self-test (positive control) failed: the gate is not trusted")
    lst = work / "gate_assets.txt"
    lst.write_text("".join(str(p) + "\n" for p in assets), encoding="utf-8")
    rep = work / "gate_report.json"
    g = subprocess.run([sys.executable, "-I", str(GATE), "--identity-file", str(identity), "--list", str(lst),
                        "--report", str(rep)], capture_output=True, text=True)
    report = json.loads(rep.read_text(encoding="utf-8")) if rep.is_file() else {}
    if report:
        shutil.copyfile(rep, ledgers / "IDENTIFIER_GATE_REPORT.json")      # masked by the gate
    labels = sorted(a["asset"] for a in report.get("per_asset", []))
    if g.returncode != 0:
        raise Refusal(f"identifier gate exit {g.returncode} (verdict {report.get('verdict', 'none')}, "
                      f"{len(report.get('hits', []))} hit row(s) in "
                      f"{len({h['asset'] for h in report.get('hits', [])})} asset(s); masked report in ledgers/)")
    if report.get("verdict") != "PASS" or labels != sorted(p.name for p in assets) or report.get("declared_residual"):
        raise Refusal("identifier gate: report does not cover exactly the published assets with PASS")
    return report


def _opaque_members(data: bytes, where: str, out: list):
    if data[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for i in z.infolist():
                    if not i.is_dir():
                        _opaque_members(z.read(i), f"{where}!{i.filename}", out)
            return
        except zipfile.BadZipFile:
            pass
    if data[:4] in (b"PAR1", b"\x28\xb5\x2f\xfd"):
        out.append((where, data))


def scan_opaque(identity: Path, report: dict, assets: list[Path], declared: int) -> dict:
    """Decode the opaque compressed members the gate counted (Parquet via pyarrow) and scan them with the gate's
    scanner; undecoded members must equal the operator's declaration."""
    total = sum(a.get("opaque_compressed_candidates", 0) for a in report.get("per_asset", []))
    res = {"opaque_candidates": total, "decoded": 0, "undecoded": 0, "hits": 0}
    if total:
        S = _load(GATE.parent / "scan_identifier.py", "scan_identifier")
        token = S.load_token(str(identity), "allowed_folders")
        try:
            import pyarrow as pa
            import pyarrow.parquet as pq
        except ImportError:
            pa = pq = None
        for p in assets:
            if not any(a["asset"] == p.name and a.get("opaque_compressed_candidates") for a in report["per_asset"]):
                continue
            found: list = []
            _opaque_members(p.read_bytes(), p.name, found)
            for where, data in found:
                if pq is None or data[:4] != b"PAR1":
                    res["undecoded"] += 1
                    continue
                t = pq.read_table(io.BytesIO(data))
                sink = io.BytesIO()
                with pa.ipc.new_stream(sink, t.schema) as w:
                    w.write_table(t)
                sc = S.Scanner(token)
                sc.leaf(sink.getvalue(), where)
                res["decoded"] += 1
                res["hits"] += len(sc.hits)
    if res["hits"]:
        raise Refusal(f"identifier found in {res['hits']} decoded opaque member row(s)")
    if res["undecoded"] != declared:
        raise Refusal(f"{res['undecoded']} opaque compressed member(s) could not be decoded; --opaque-declared is "
                      f"{declared} (declare them only after a separate decode)")
    return res


# --------------------------------------------------------------------------------------------- outputs
BODY_HEAD = """# StatExplore {v} (DRAFT release body - generated by mk_release_v160.py {bv})

Build commit `{c}`. Published only after every mandatory gate (G0-G6) is green (OWN-160-01); the assets below are the
exact qualified bytes (copied, hash-checked) plus the newly built evidence and public fixture derivative. Every asset
passed the identifier gate (OWN-160-14) with no declared residual.

| Asset | Bytes | SHA-256 | Source |
|---|---:|---|---|
"""
BODY_TAIL = """
`SHA256SUMS.txt` lists every asset above. The `*.public-N.zip` archives of earlier versions are the cleaned INT-151-11
privacy derivatives (OWN-160-13); the earlier release pages and their assets are unchanged. Verify a download with
`sha256sum -c SHA256SUMS.txt` (or `Get-FileHash -Algorithm SHA256`).
"""


def write_outputs(out: Path, assets_dir: Path, table: list[dict], meta: dict) -> None:
    sums = "".join(f"{r['sha256']}  {r['asset']}\n" for r in sorted(table, key=lambda r: r["asset"]))
    (assets_dir / "SHA256SUMS.txt").write_bytes(sums.encode("ascii"))
    man = dict(meta, assets=sorted(table, key=lambda r: r["asset"]))
    (out / "RELEASE_MANIFEST.json").write_bytes((json.dumps(man, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    body = BODY_HEAD.format(v=meta["version"], bv=BUILDER_VERSION, c=meta["commit"])
    for r in sorted(table, key=lambda r: r["asset"]):
        body += f"| `{r['asset']}` | {r['size']} | `{r['sha256']}` | {r['source']} |\n"
    (out / "RELEASE_BODY_DRAFT.md").write_bytes((body + BODY_TAIL).encode("utf-8"))


def build(a: argparse.Namespace) -> dict:
    t0 = time.perf_counter()
    v = a.version
    if not re.fullmatch(r"[0-9a-f]{40}", a.commit or ""):
        raise Refusal("--commit: the full 40-hex build commit is required")
    out = Path(a.out)
    if out.exists() and any(out.iterdir()):
        raise Refusal("output folder is not empty (refusing to mix runs)")
    identity = Path(a.identity_file)
    if not identity.is_file():
        raise Refusal("identity file not found")
    out.mkdir(parents=True, exist_ok=True)
    stage, ledgers = out / ".staging", out / "ledgers"
    stage.mkdir()
    ledgers.mkdir()
    work = Path(tempfile.mkdtemp(prefix="mkrel_", dir=out))
    nm = names(v)
    epoch = epoch_tuple(a.epoch)
    try:
        pinned = read_sums(Path(a.qualified_manifest))
        table: list[dict] = []

        def add(key_or_name: str, source: str, detail: str):
            n = nm.get(key_or_name, key_or_name)
            p = stage / n
            table.append({"asset": n, "size": p.stat().st_size, "sha256": sha_file(p), "source": source,
                          "detail": detail})

        # PF private parent: qualified input, never published
        pf_priv = Path(a.pf_private)
        if not pf_priv.is_file():
            raise Refusal("missing PF v0.18.0 private archive")
        if pinned.get(pf_priv.name) != sha_file(pf_priv):
            raise Refusal("PF private parent: not in the qualified manifest or SHA-256 differs")
        for key, arg in (("portable", a.portable), ("source", a.source), ("kit", a.kit), ("ata_kit", a.ata_kit)):
            copy_qualified(Path(arg), stage / nm[key], pinned, nm[key])
            add(key, "copied-qualified", "byte-for-byte copy; SHA-256 = qualified manifest")
        check_source_zip(stage / nm["source"], v, a.commit)
        runner = Path(a.runner)
        if runner.is_dir():
            build_runner(runner, stage / nm["runner"], v, epoch)
            if nm["runner"] in pinned and pinned[nm["runner"]] != sha_file(stage / nm["runner"]):
                raise Refusal("runner: the rebuilt runner ZIP differs from the qualified hash")
            add("runner", "built-deterministic", "runner folder packed with fixed metadata")
        else:
            copy_qualified(runner, stage / nm["runner"], pinned, nm["runner"])
            add("runner", "copied-qualified", "byte-for-byte copy; SHA-256 = qualified manifest")
        cited = cited_paths([Path(x) for x in a.records or []], Path(a.cited_list) if a.cited_list else None)
        if not cited and not a.allow_no_citations:
            raise Refusal("no cited evidence paths found in the records (pass --allow-no-citations to accept)")
        ev = build_evidence(Path(a.evidence_dir), stage / nm["evidence"], v, epoch, cited, ledgers)
        add("evidence", "built-deterministic", f"{ev['members']} members; {ev['cited_paths_checked']} cited paths "
            "checked")
        ids = identity_emails(identity)
        if a.private_ids:
            pf = _load(PF_TOOL, "make_public_fixtures")
            ids |= pf.read_ids(Path(a.private_ids))
        pfr = build_pf_public(pf_priv, stage / nm["pf_public"], ids, ledgers)
        add("pf_public", "built-deterministic", f"public derivative of the PF v0.18.0 private parent "
            f"{pinned[pf_priv.name]}; {pfr['changed']} changed, {pfr['identical']} identical members")
        dfolder = Path(a.derivatives_dir)
        dpins = Path(a.derivatives_pins) if a.derivatives_pins else PRIV_DOCS / "ledgers" / "DERIVATIVES_SHA256SUMS.txt"
        ddoc = Path(a.derivatives_doc) if a.derivatives_doc else (
            None if a.derivatives_pins else PRIV_DOCS / "PRIVACY_DERIVATIVES.md")
        ders = check_derivatives(dfolder, dpins, ddoc, a.expect_derivatives)
        (ledgers / "DERIVATIVES_CHECK.txt").write_bytes(
            "".join(f"{h}  {n}  OK (folder SUMS = committed SUMS = bytes)\n" for n, h in sorted(ders.items()))
            .encode("utf-8"))
        for n in sorted(ders):
            shutil.copyfile(dfolder / n, stage / n)
            if sha_file(stage / n) != ders[n]:
                raise Refusal(f"derivatives: copy of {n} is not byte-identical")
            add(n, "derivative", "INT-151-11 privacy derivative (OWN-160-13), attached as-is")
        if len({r["asset"] for r in table}) != len(table):
            raise Refusal("duplicate asset name")
        published = sorted(stage / r["asset"] for r in table)
        if {p.name for p in stage.iterdir()} != {p.name for p in published}:
            raise Refusal("staging folder holds files outside the published set")
        report = run_gate(identity, published, work, ledgers)
        opaque = scan_opaque(identity, report, published, a.opaque_declared)
        meta = {"version": v, "commit": a.commit, "builder": BUILDER_VERSION, "epoch": list(epoch),
                "rebuild_environment": {"python": platform.python_version(), "zlib": zlib.ZLIB_RUNTIME_VERSION},
                "identifier_gate": {"version": report["gate"], "scanner": report.get("scanner"), "self_test": "passed",
                                    "verdict": report["verdict"], "assets": report["assets"],
                                    "expect_residual": [], "opaque": opaque}}
        if a.dry_run:
            shutil.rmtree(stage)
            return {"dry_run": True, "assets": len(table), "seconds": round(time.perf_counter() - t0, 2),
                    "gate": report["verdict"]}
        assets = out / "assets"
        stage.rename(assets)
        write_outputs(out, assets, table, meta)
        return {"dry_run": False, "assets": len(table), "seconds": round(time.perf_counter() - t0, 2),
                "gate": report["verdict"]}
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)


def parse(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--version", default="1.6.0")
    ap.add_argument("--commit")
    ap.add_argument("--qualified-manifest")
    for k in ("portable", "source", "kit", "ata-kit", "runner", "pf-private", "evidence-dir", "derivatives-dir",
              "identity-file", "out"):
        ap.add_argument("--" + k)
    ap.add_argument("--records", nargs="*", default=[])
    ap.add_argument("--cited-list")
    ap.add_argument("--allow-no-citations", action="store_true")
    ap.add_argument("--derivatives-pins")
    ap.add_argument("--derivatives-doc")
    ap.add_argument("--expect-derivatives", type=int, default=8)
    ap.add_argument("--private-ids")
    ap.add_argument("--epoch", default=DEFAULT_EPOCH)
    ap.add_argument("--opaque-declared", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--synthetic-dry-run", metavar="SCRATCH")
    a = ap.parse_args(argv)
    if not a.synthetic_dry_run:
        need = ("commit", "qualified_manifest", "portable", "source", "kit", "ata_kit", "runner", "pf_private",
                "evidence_dir", "derivatives_dir", "identity_file", "out")
        miss = [n for n in need if not getattr(a, n)]
        if miss:
            ap.error("missing: " + ", ".join("--" + n.replace("_", "-") for n in miss))
    return a


def synthetic_dry_run(scratch: Path) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import release_synth as RS
    scratch.mkdir(parents=True, exist_ok=True)
    inp = RS.make_inputs(scratch / "inputs")
    res = []
    for run in ("run1", "run2"):
        t0 = time.perf_counter()
        r = build(parse(RS.argv(inp, scratch / run)))
        res.append((run, r, round(time.perf_counter() - t0, 2)))
        print(f"{run}: {r['assets']} assets, gate {r['gate']}, {res[-1][2]} s")
    same = RS.tree_bytes(scratch / "run1") == RS.tree_bytes(scratch / "run2")
    print("byte-identical rebuild:", same)
    return 0 if same else 1


def main(argv=None) -> int:
    a = parse(argv)
    try:
        if a.synthetic_dry_run:
            return synthetic_dry_run(Path(a.synthetic_dry_run))
        r = build(a)
    except Refusal as e:
        print(f"REFUSED: {e}")
        return 1
    print(f"{'DRY RUN ' if r['dry_run'] else ''}OK: {r['assets']} assets, identifier gate {r['gate']}, "
          f"{r['seconds']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
