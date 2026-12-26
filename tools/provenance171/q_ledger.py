"""V171-11: original -> public digest ledger of sealed qualification archives (v1.7.0 Q1 and Q2).

For every sealed archive: the seal record, the original archive, the copy inside the private raw evidence ZIP and the public
derivative inside the published evidence ZIP are tied together by SHA-256; then every member (nested ZIPs included) is
mapped original -> public and every difference is PROVED to be the sanitizer's:

  identical            same bytes (compared by SHA-256)
  sanitized            Redactor.redact_bytes(original) of the evidence sanitizer gives exactly the public bytes; independently of
                       the sanitizer, the public bytes with its tokens cut out are the original's bytes in the same order
  reissued manifest    a hash manifest: every line equals the original line (after the same redaction) except the SHA-256 field;
                       the old field is the SHA-256 of the original member, the new one that of the public member
  rebuilt container    a nested ZIP whose changed members are listed one by one below it (same names and order)

and the whole sanitizer is re-run on the original archive: its output must be the public archive byte for byte.
Anything else is a FAILED row and exit status 1.

    python -I -B tools/provenance171/q_ledger.py --identity-file <private json> --seals <folder with the originals and seals>
        --raw-evidence <private raw evidence zip> --public-evidence <published evidence zip>
        --commits tooling.json --out <private folder>

Private output: write it outside the repository. The tool prints counts and digests, never a member's content or an identity.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import json
import re
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FIELDS = ['archive', 'container', 'original_path', 'public_path', 'original_sha256', 'public_sha256', 'original_size', 'public_size',
          'relation', 'sanitizer_rules', 'in_internal_manifest', 'proof']
TOKENS = re.compile(rb'REDACTED-(?:USER|COMPUTER|EMAIL|SID|ORG)')
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


def _sanitizer():
    spec = importlib.util.spec_from_file_location('sx_san', REPO / 'tools' / 'sanitize_evidence_v151.py')
    m = importlib.util.module_from_spec(spec)
    sys.modules['sx_san'] = m
    spec.loader.exec_module(m)
    return m


def token_alignment(old: bytes, new: bytes) -> bool:
    """True when `new` with its tokens removed is `old` with some text removed: every literal piece occurs in order."""
    pieces, pos = TOKENS.split(new), 0
    for i, p in enumerate(pieces):
        j = old.find(p, pos) if i else (0 if old.startswith(p) else -1)
        if j < 0:
            return False
        pos = j + len(p)
    return old.endswith(pieces[-1])


def manifest_proof(red, old: bytes, new: bytes, orig: dict, pub: dict, rename: dict) -> str | None:
    """None when `new` is `old` (redacted) with only the hash fields of changed members replaced, else the reason."""
    a, b = red.redact_bytes(old)[0].splitlines(), new.splitlines()
    if len(a) != len(b):
        return 'line count differs'
    names = {k.casefold(): k for k in orig}
    for la, lb, lo in zip(a, b, old.splitlines()):
        if la == lb:
            continue
        ha, hb = (re.search(rb'(?i)\b[0-9a-f]{64}\b', x) for x in (la, lb))
        if not ha or not hb or la[:ha.start()] != lb[:hb.start()] or la[ha.end():] != lb[hb.end():]:
            return 'a line differs outside its SHA-256 field'
        path = lo.split(ha.group(), 1)[-1].strip().lstrip(b'*').decode('utf-8', 'replace').replace('\\', '/')
        m = names.get(path.casefold()) or names.get(path.removeprefix('./').casefold())
        if m is None:
            hits = [k for k in orig if sha(orig[k]).encode() == ha.group().lower()]
            m = hits[0] if len(hits) == 1 else None
        if m is None or sha(orig[m]).encode() != ha.group().lower() or sha(pub[rename[m]]).encode() != hb.group().lower():
            return 'a re-issued SHA-256 is not that of the public member'
    return None


def _members(raw: bytes):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return [(i.filename, z.read(i)) for i in z.infolist() if not i.is_dir()]


def _one(z: zipfile.ZipFile, name: str) -> bytes:
    hits = [n for n in z.namelist() if n.rsplit('/', 1)[-1] == name]
    if len(hits) != 1:
        raise SystemExit(f'{name}: {len(hits)} members of that name in the evidence ZIP')
    return z.read(hits[0])


def _listed(data: bytes) -> dict:
    out = {}
    for ln in data.decode('utf-8-sig').splitlines():
        if ln.strip():
            h, _, n = ln.partition('  ')
            out[n] = h
    return out


def map_archive(S, red, archive: str, container: str, a: bytes, b: bytes, rows: list) -> int:
    """append one row per member; returns the number of failed proofs"""
    A, B = _members(a), _members(b)
    orig, pub = dict(A), dict(B)
    if len(A) != len(B) or len(orig) != len(A) or len(pub) != len(B):
        rows.append(dict.fromkeys(FIELDS, '') | {'archive': archive, 'container': container, 'relation': 'FAILED', 'proof': 'member lists differ'})
        return 1
    rename = {n: m for (n, _x), (m, _y) in zip(A, B)}
    la, lb = (_listed(x['SHA256SUMS.txt']) if 'SHA256SUMS.txt' in x else None for x in (orig, pub))
    bad = 0
    for n, d in A:
        m, e = rename[n], pub[rename[n]]
        rules, proof, rel = '', 'SHA-256 equal', 'identical'
        if m != red.redact_str(n):
            rel, proof = 'FAILED', 'the public name is not the redacted original name'
        elif d != e:
            new, counts = red.redact_bytes(d)
            rules = ';'.join(f'{k}={v}' for k, v in sorted(counts.items()))
            if zipfile.is_zipfile(io.BytesIO(d)) and S.kind_of(n, d) == 'zip':
                rel, proof = 'rebuilt container', 'members listed under this container'
                bad += map_archive(S, red, archive, f'{container}!{n}', d, e, rows)
            elif new == e and token_alignment(d, e):
                rel, proof = 'sanitized', 'sanitizer re-run on the member = public bytes; bytes outside the tokens unchanged'
            elif S.is_manifest(n, d) and (why := manifest_proof(red, d, e, orig, pub, rename)) is None:
                rel, proof = 'reissued manifest', 'only SHA-256 fields differ; old = original member, new = public member' + (' (+ redaction)' if counts else '')
            else:
                rel, proof = 'FAILED', 'the difference is not explained by the sanitizer rules' + (f': {why}' if S.is_manifest(n, d) else '')
        listed = ''
        if la is not None and n != 'SHA256SUMS.txt':
            ok = la.get(n) == sha(d) and lb.get(m) == sha(e)
            listed = 'both verify' if ok else 'FAILED'
            bad += not ok
        bad += rel == 'FAILED'
        rows.append({'archive': archive, 'container': container, 'original_path': n, 'public_path': m, 'original_sha256': sha(d),
                     'public_sha256': sha(e), 'original_size': len(d), 'public_size': len(e), 'relation': rel, 'sanitizer_rules': rules,
                     'in_internal_manifest': listed, 'proof': proof})
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='original -> public digest ledger')
    for k in ('identity-file', 'seals', 'raw-evidence', 'public-evidence', 'commits', 'out'):
        ap.add_argument('--' + k, type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.resolve().is_relative_to(REPO):
        raise SystemExit('refused: the ledger is private; choose a folder outside the repository')
    a.out.mkdir(parents=True, exist_ok=True)
    S = _sanitizer()
    ident = S.Identity.load(identity_file=str(a.identity_file))
    red = S.Redactor(ident)
    summary, archives, failed = {}, [], 0
    with zipfile.ZipFile(a.raw_evidence) as zr, zipfile.ZipFile(a.public_evidence) as zp:
        for sealf in sorted(a.seals.glob('*.seal.json')):
            seal = json.loads(sealf.read_text(encoding='utf-8'))
            name = seal['archive']
            o, r, p = (a.seals / name).read_bytes(), _one(zr, name), _one(zp, name)
            rows: list = []
            bad = map_archive(S, red, name, name, o, p, rows)
            again = S.sanitize_archive(o, name, ident)[0]
            mo, mp = dict(_members(o))['SHA256SUMS.txt'], dict(_members(p))['SHA256SUMS.txt']
            chain = {'original_is_the_sealed_archive': sha(o) == seal['sha256'], 'raw_evidence_copy_is_the_original': r == o,
                     'original_manifest_is_the_sealed_manifest': sha(mo) == seal['manifest_sha256'],
                     'sanitizer_rerun_on_the_original_is_the_public_archive': again == p, 'late_writes': seal['late_writes'] == []}
            bad += sum(not v for v in chain.values())
            failed += bad
            rel: dict = {}
            rules: dict = {}
            for x in rows:
                rel[x['relation']] = rel.get(x['relation'], 0) + 1
                for t in filter(None, x['sanitizer_rules'].split(';')):
                    k, v = t.split('=')
                    rules[k] = rules.get(k, 0) + int(v)
            top = [x for x in rows if x['container'] == name]
            archives.append({'archive': name, 'original_sha256': sha(o), 'public_sha256': sha(p), 'original_size': len(o), 'public_size': len(p),
                             'manifest_original_sha256': sha(mo), 'manifest_public_sha256': sha(mp), 'manifest_entries': seal['entries'],
                             'manifest_lines_reissued': sum(1 for x, y in zip(mo.splitlines(), mp.splitlines()) if x != y)})
            summary[name] = {**archives[-1], 'chain': chain, 'members_top_level': len(top), 'rows_with_nested': len(rows),
                             'relations': dict(sorted(rel.items())), 'redactions_by_rule': dict(sorted(rules.items())), 'failed': bad}
            with (a.out / f'MEMBERS_{name.split("_")[2]}.csv').open('w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, FIELDS, lineterminator='\n'); w.writeheader(); w.writerows(rows)
            print(name, json.dumps(summary[name], sort_keys=True), flush=True)
    with (a.out / 'ARCHIVES.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(archives[0]), lineterminator='\n'); w.writeheader(); w.writerows(archives)
    tooling = json.loads(a.commits.read_text(encoding='utf-8'))
    with (a.out / 'TOOLING.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(tooling[0]), lineterminator='\n'); w.writeheader(); w.writerows(tooling)
    out = {'sanitizer': f'sanitize_evidence_v151 {S.TOOL_VERSION}', 'sanitizer_sha256': sha((REPO / 'tools/sanitize_evidence_v151.py').read_bytes()),
           'raw_evidence_sha256': sha(a.raw_evidence.read_bytes()), 'public_evidence_sha256': sha(a.public_evidence.read_bytes()),
           'archives': summary, 'failed': failed}
    (a.out / 'SUMMARY.json').write_text(json.dumps(out, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    print('LEDGER', 'OK' if not failed else f'FAILED ({failed})')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
