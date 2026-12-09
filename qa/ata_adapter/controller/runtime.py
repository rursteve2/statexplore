"""Candidate R runtime / package inventory (adapter 0.6.0, EXT-A5-07).

Adapters up to 0.5.0 accepted exactly one R runtime: the bundled R / rlib files of the accepted Alpha.2 portable
(`adapter.verify_runtime`, 144 packages in `reference/Accepted_R_Package_Lock.json`). The Alpha.5 / Alpha.6 candidates
bundle 157 packages: the 144 baseline packages byte-identical + 13 approved additions (flexplot 0.27.0, REQ-07 / D-02,
and its dependencies). A candidate run under 0.5.0 therefore blocked before any case.

This module adds a second, explicitly named runtime rule without touching the first:

  ACCEPTED_ALPHA2_PORTABLE   (unchanged, adapter.verify_runtime) every R / rlib file equals the accepted Alpha.2 portable.
  CANDIDATE_INVENTORY_1.4.0-alpha.6   (new) the runtime must be EXACTLY the candidate inventory
      reference/runtime/Candidate_Runtime_Inventory_1.4.0-alpha.6.json  (SHA-256 pinned below), which is verified
      independently against the original trust anchors:
        1. the inventory, the approved-additions list and the historical lock are the pinned files (code constants);
        2. Alpha.2 anchor: Rscript and every R/ and rlib/ file of the pinned Alpha.2 portable ZIP (except its
           rlib/packages.lock.json, which IS the historical lock, and the optional R uninstall log) must be on disk
           byte-identical AND be listed with that SHA-256 in the inventory: R runtime and all baseline package files
           unchanged;
        3. every other inventory file belongs to an approved addition's package folder or is the candidate lock;
        4. disk == inventory: the same file set (no extra, no missing file) and every SHA-256 equal;
        5. package identity read independently from each package folder's DESCRIPTION (Package, Version) equals the
           expected set = historical lock (144, versions unchanged) + approved additions (13, exact versions), and each
           package folder's tree fingerprint equals the inventory;
        6. the candidate's rlib/packages.lock.json equals that expected set exactly (R version included).
      Any unapproved extra package or file, missing file, other version or altered byte fails the run before a case.

The historical lock file and every older rule stay byte-identical; archives written before 0.6.0 carry no runtime rule
and are scored against the historical lock as before (`pins_for(None)`).

Adapter 0.7.0 (ATA-CONTRACT-1.7.0) adds the rule CANDIDATE_INVENTORY_1.4.0-alpha.7 for the alpha.7 candidate; the
alpha.6 rule stays (its inventory file and pin unchanged) so that 0.6.0 archives replay with --legacy. No R package was
added in alpha.7: the build source r/library holds every rlib file of the alpha.6 inventory byte-identical (only
help / doc / html files the build excludes are extra), and the package set is the same historical lock + the same 13
approved additions (the alpha.6 additions list and pin are reused). The alpha.7 inventory therefore starts as the alpha.6
content with candidate "1.4.0-alpha.7".
Adapter 0.8.0 (ATA-CONTRACT-1.8.0, candidate 1.4.0-beta.1) keeps this rule unchanged: no workstream changed the R
library (r/packages.lock.json is byte-identical to v1.4.0-alpha.7), so the beta.1 runtime IS the alpha.7 inventory (rule
name, file and pin 622b2490 unchanged; the inventory's "candidate" field names the release that first carried it).
Adapter 0.9.0 (ATA-CONTRACT-1.8.0, Beta.2 candidate reporting 1.4.0) keeps it unchanged as well: r/packages.lock.json is
byte-identical to beta.1 / alpha.7 (no workstream changed the R library), so the Beta.2 runtime is the alpha.7 inventory.
    INTEGRATOR TODO (build time): after building the Beta.2 (1.4.0) portable, run
        python reference/runtime/build_inventory.py <dist>/StatExplore
    It writes reference/runtime/Candidate_Runtime_Inventory_1.4.0-alpha.7.json from the BUILD and prints its SHA-256.
    If that equals INVENTORY_PIN below, nothing changes (expected). Otherwise review the difference: a changed runtime
    needs a NEW rule / file for the new candidate (do not overwrite the alpha.7 file: 0.7.0 / 0.8.0 archives replay
    against it); then rerun qa/ata_adapter/tests/test_x17.py, test_x18.py and test_v090.py.
Standard library only.
"""
import csv
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / 'reference/runtime'
CANDIDATE = '1.4.0-alpha.7'              # adapter 0.7.0 - 0.9.0: the current candidate runtime (beta.1 = beta.2 = alpha.7 runtime)
CANDIDATE_A6 = '1.4.0-alpha.6'           # adapter 0.6.0 archives (legacy replay)
SCHEMA = 'sx-ata-runtime-inventory/1'
INVENTORY = DIR / 'Candidate_Runtime_Inventory_1.4.0-alpha.7.json'
INVENTORY_A6 = DIR / 'Candidate_Runtime_Inventory_1.4.0-alpha.6.json'
ADDITIONS = DIR / 'Approved_R_Package_Additions_1.4.0-alpha.6.csv'   # alpha.7: no new package; the same approved list
BASELINE_LOCK = ROOT / 'reference/Accepted_R_Package_Lock.json'
# Trust pins (part of the controller digest). The historical lock is pinned for the first time here; its bytes are
# unchanged since Alpha.2 (also compared with the pinned Alpha.2 portable at run time).
BASELINE_LOCK_PIN = '812edbf6d075e952196c798ed40a95b10b3d622c147d68f8493621bee0c84823'
ADDITIONS_PIN = '21ac8fef26b723c9178d4481c22f9add316e537867ef675adb6192ab0148461a'
INVENTORY_PIN = '622b2490f1cda22cce9602183562986c0405d0686ba298c1468ebe3fc5cf7720'      # alpha.7 (see the integrator TODO above)
INVENTORY_PIN_A6 = '778cc861ad537edbff57e1b945c32725fb5045a0ad2fb9bfaa71cde2810fbadc'   # alpha.6, unchanged
RULE_ACCEPTED = 'ACCEPTED_ALPHA2_PORTABLE'
RULE_CANDIDATE = 'CANDIDATE_INVENTORY_' + CANDIDATE
RULE_CANDIDATE_A6 = 'CANDIDATE_INVENTORY_' + CANDIDATE_A6
RULES = (RULE_ACCEPTED, RULE_CANDIDATE, RULE_CANDIDATE_A6)
CANDIDATE_RULES = (RULE_CANDIDATE, RULE_CANDIDATE_A6)


def rule_files(rule):
    """(candidate version, inventory file, inventory pin) of a candidate rule, read from the module at call time."""
    require(rule in CANDIDATE_RULES, 'unknown candidate runtime rule ' + repr(rule))
    return (CANDIDATE, INVENTORY, INVENTORY_PIN) if rule == RULE_CANDIDATE else (CANDIDATE_A6, INVENTORY_A6, INVENTORY_PIN_A6)
LOCK_REL = 'rlib/packages.lock.json'
ANCHOR_LOCK_MEMBER = 'StatExplore/rlib/packages.lock.json'
OPTIONAL_RUNTIME = {'r/unins000.dat', 'r/unins000.exe'}   # the R installer's uninstall log (adapter 0.4.5, AUD22-06)


class RuntimeInventoryError(ValueError):
    """The runtime is not the pinned candidate inventory (fail closed)."""


def require(ok, msg):
    if not ok:
        raise RuntimeInventoryError(msg)


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def _unique(pairs):
    keys = [k for k, _ in pairs]
    require(len(keys) == len(set(keys)), 'duplicate JSON object key')
    return dict(pairs)


def load_json_bytes(b):
    return json.loads(b.decode('utf-8'), object_pairs_hook=_unique,
                      parse_constant=lambda v: (_ for _ in ()).throw(ValueError('nonstandard JSON ' + v)))


def baseline_lock():
    b = BASELINE_LOCK.read_bytes()
    require(sha_bytes(b) == BASELINE_LOCK_PIN, 'historical R package lock differs from its pin')
    return load_json_bytes(b)


def approved_additions():
    """{package: version} of the approved additions (pinned CSV: package, version, approval)."""
    b = ADDITIONS.read_bytes()
    require(sha_bytes(b) == ADDITIONS_PIN, 'approved R package additions list differs from its pin')
    rows = list(csv.DictReader(b.decode('utf-8').splitlines()))
    require(rows and all(set(r) == {'package', 'version', 'approval'} and r['package'] and r['version'] and r['approval']
                         for r in rows), 'approved additions list malformed')
    names = [r['package'] for r in rows]
    require(len(names) == len(set(names)), 'approved additions list names a package twice')
    return {r['package']: r['version'] for r in rows}


def expected_packages():
    """The complete expected candidate lock: historical lock (unchanged versions) + approved additions."""
    base = baseline_lock(); add = approved_additions()
    clash = sorted(set(add) & set(base['packages']))
    require(not clash, 'an approved addition is a baseline package (a changed baseline version is not an addition): ' + ', '.join(clash))
    return {'R': base['R'], 'packages': {**base['packages'], **add}}


def pins_for(rule):
    """The package pins a case of a run under `rule` is checked against (None = archive before 0.6.0: historical lock)."""
    if rule in (None, RULE_ACCEPTED):
        return baseline_lock()
    require(rule in CANDIDATE_RULES, 'unknown runtime rule ' + repr(rule))
    inventory(rule)   # the pinned inventory must still be the one the rule names
    return expected_packages()


def inventory(rule=RULE_CANDIDATE):
    cand, path, pin = rule_files(rule)
    b = path.read_bytes()
    require(sha_bytes(b) == pin, 'candidate runtime inventory differs from its pin')
    inv = load_json_bytes(b)
    require(set(inv) == {'schema', 'candidate', 'R', 'rscript_sha256', 'baseline_lock_sha256', 'approved_additions_sha256',
                         'candidate_lock_sha256', 'packages', 'files'}, 'candidate runtime inventory fields')
    require(inv['schema'] == SCHEMA and inv['candidate'] == cand, 'candidate runtime inventory schema / candidate')
    require(inv['baseline_lock_sha256'] == BASELINE_LOCK_PIN and inv['approved_additions_sha256'] == ADDITIONS_PIN,
            'candidate runtime inventory was built from other trust files')
    exp = expected_packages()
    require(inv['R'] == exp['R'], 'candidate runtime inventory names another R version')
    require({k: v['version'] for k, v in inv['packages'].items()} == exp['packages'],
            'candidate runtime inventory package set is not historical lock + approved additions')
    return inv


# ---- disk scan (also used by the builder) ---------------------------------------------------------------------------------
def scan(base):
    """{relative posix path: SHA-256} of every file under base/R and base/rlib."""
    base = Path(base); out = {}
    for folder in ('R', 'rlib'):
        for p in sorted((base / folder).rglob('*')):
            if p.is_file():
                out[p.relative_to(base).as_posix()] = sha_file(p)
    return out


def dcf(text):
    """Fields of an R DESCRIPTION file (Debian control format; continuation lines start with white space)."""
    out = {}; key = None
    for line in text.splitlines():
        if line[:1] in (' ', '\t') and key:
            out[key] += '\n' + line.strip()
        elif ':' in line:
            key, v = line.split(':', 1); key = key.strip(); out[key] = v.strip()
    return out


def package_folders(files):
    """{package folder name: prefix} for rlib/<pkg>/DESCRIPTION and R/library/<pkg>/DESCRIPTION."""
    out = {}
    for rel in files:
        parts = rel.split('/')
        if parts[-1] != 'DESCRIPTION':
            continue
        if len(parts) == 3 and parts[0] == 'rlib':
            name, prefix = parts[1], 'rlib/' + parts[1] + '/'
        elif len(parts) == 4 and parts[:2] == ['R', 'library']:
            name, prefix = parts[2], 'R/library/' + parts[2] + '/'
        else:
            continue
        require(name not in out, 'package folder ' + name + ' exists twice')
        out[name] = prefix
    return out


def tree_sha(files, prefix):
    h = hashlib.sha256(); n = 0
    for rel in sorted(k for k in files if k.startswith(prefix)):
        h.update(rel[len(prefix):].encode('utf-8') + b'\0' + files[rel].encode('ascii') + b'\n'); n += 1
    return h.hexdigest(), n


def describe(base, files):
    """{package: {version, location, files, tree_sha256}} read from the DESCRIPTION files on disk."""
    out = {}
    for name, prefix in package_folders(files).items():
        d = dcf((Path(base) / (prefix + 'DESCRIPTION')).read_bytes().decode('utf-8', 'replace'))
        require(d.get('Package') == name, f'package folder {name} holds package {d.get("Package")!r}')
        t, n = tree_sha(files, prefix)
        out[name] = {'version': d.get('Version'), 'location': prefix.rstrip('/'), 'files': n, 'tree_sha256': t}
    return out


def build(base):
    """The inventory of the runtime at `base` (a folder holding R/ and rlib/); used by reference/runtime/build_inventory.py.
    It records what is on disk; `verify_candidate` then proves it against the trust anchors."""
    base = Path(base); files = scan(base)
    lock = load_json_bytes((base / LOCK_REL).read_bytes())
    return {'schema': SCHEMA, 'candidate': CANDIDATE, 'R': lock['R'], 'rscript_sha256': files['R/bin/x64/Rscript.exe'],
            'baseline_lock_sha256': sha_bytes(BASELINE_LOCK.read_bytes()), 'approved_additions_sha256': sha_bytes(ADDITIONS.read_bytes()),
            'candidate_lock_sha256': files[LOCK_REL], 'packages': describe(base, files), 'files': files}


def verify_candidate(portable, rscript, rlib, rule=RULE_CANDIDATE):
    """Prove that the runtime used (rscript / rlib, siblings under one folder) is exactly the pinned candidate inventory
    of `rule` and that its baseline part is byte-identical to the accepted Alpha.2 portable (module text). Returns the
    number of files verified."""
    inv = inventory(rule); exp = expected_packages(); add = approved_additions()
    base = Path(rlib).resolve().parent
    require(Path(rlib).resolve() == base / 'rlib' and Path(rscript).resolve() == base / 'R/bin/x64/Rscript.exe',
            'select exact portable R and rlib siblings')
    disk = scan(base)
    fold = {k.casefold(): k for k in disk}
    require(len(fold) == len(disk), 'runtime file names collide case-insensitively')
    listed = {k.casefold(): k for k in inv['files']}
    require(len(listed) == len(inv['files']), 'inventory file names collide case-insensitively')
    # 4. disk == inventory (exact set, exact bytes)
    extra = sorted(fold[k] for k in set(fold) - set(listed)); gone = sorted(listed[k] for k in set(listed) - set(fold))
    require(not extra, 'unexpected runtime files (not in the candidate inventory): ' + ', '.join(extra[:5]))
    require(not gone, 'runtime files missing (listed in the candidate inventory): ' + ', '.join(gone[:5]))
    bad = sorted(k for k in fold if disk[fold[k]] != inv['files'][listed[k]])
    require(not bad, 'runtime file differs from the candidate inventory: ' + ', '.join(fold[k] for k in bad[:5]))
    require(disk['R/bin/x64/Rscript.exe'] == inv['rscript_sha256'] == sha_file(rscript), 'Rscript differs from the candidate inventory')
    # 2. Alpha.2 anchor: R and every baseline package file byte-identical to the pinned accepted portable
    anchored = set()
    with zipfile.ZipFile(portable) as z:
        names = [n for n in z.namelist() if n.endswith('/R/bin/x64/Rscript.exe')]
        require(len(names) == 1, 'portable R locator ambiguous')
        require(sha_bytes(z.read(names[0])) == disk['R/bin/x64/Rscript.exe'], 'Rscript differs from the accepted portable')
        require(z.read(ANCHOR_LOCK_MEMBER) == BASELINE_LOCK.read_bytes(), 'historical R package lock differs from the accepted portable')
        for info in z.infolist():
            if info.is_dir() or not info.filename.startswith(('StatExplore/R/', 'StatExplore/rlib/')) or info.filename == ANCHOR_LOCK_MEMBER:
                continue
            rel = info.filename.removeprefix('StatExplore/')
            if rel.casefold() in OPTIONAL_RUNTIME and rel.casefold() not in fold:
                continue
            require(rel.casefold() in fold, 'baseline runtime file missing: ' + rel)
            require(disk[fold[rel.casefold()]] == sha_bytes(z.read(info)), 'baseline runtime file differs from the accepted Alpha.2 portable: ' + rel)
            anchored.add(rel.casefold())
    # 3. everything not anchored is an approved addition's folder or the candidate lock
    prefixes = tuple(('rlib/' + p + '/').casefold() for p in add)
    loose = sorted(fold[k] for k in set(fold) - anchored if k != LOCK_REL.casefold() and not k.startswith(prefixes))
    require(not loose, 'runtime files outside the Alpha.2 baseline and the approved additions: ' + ', '.join(loose[:5]))
    # 5. package identity read from DESCRIPTION, and the folder fingerprints
    found = describe(base, disk)
    require({k: v['version'] for k, v in found.items()} == exp['packages'],
            'installed packages (DESCRIPTION) are not historical lock + approved additions: ' +
            ', '.join(sorted(f'{k} {found.get(k, {}).get("version")}' for k in set(found) | set(exp['packages'])
                             if found.get(k, {}).get('version') != exp['packages'].get(k))[:5]))
    require(found == inv['packages'], 'package folder fingerprints differ from the candidate inventory')
    for k in add:
        require(found[k]['location'] == 'rlib/' + k, f'approved addition {k} is not installed in rlib')
    # 6. the candidate lock
    require(disk[LOCK_REL] == inv['candidate_lock_sha256'], 'candidate R package lock differs from the inventory')
    require(load_json_bytes((base / LOCK_REL).read_bytes()) == exp, 'candidate R package lock is not historical lock + approved additions')
    return len(disk)


def main(argv=None):
    """Preflight for the integrator / reviewer: python controller/runtime.py <Alpha.2 portable ZIP> <candidate folder holding
    R/ and rlib/>. Exit 0 = the runtime is exactly the pinned candidate inventory; 1 = refused (reason printed)."""
    import sys
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) != 2:
        print(main.__doc__); return 64
    base = Path(a[1])
    try:
        n = verify_candidate(Path(a[0]), base / 'R/bin/x64/Rscript.exe', base / 'rlib')
    except (ValueError, OSError) as e:
        print('RUNTIME REFUSED:', e); return 1
    print(f'RUNTIME VERIFIED: {n} files = {RULE_CANDIDATE} (inventory {INVENTORY_PIN})'); return 0


if __name__ == '__main__':
    import sys
    sys.path.insert(0, str(ROOT))
    sys.exit(main())
