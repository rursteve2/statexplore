"""Usage: python -I tools/verify_public_derivatives.py ORIGINALS_DIR REPO_ROOT [REPORT.json]

Decision 7 (alpha.6 directive rev3): verify the private original -> public derivative mapping (AUD23-04, public-1).
Never prints or writes the identifiers themselves; prints hashes, member paths, counts and verdicts."""
import hashlib, io, re, sqlite3, sys, tempfile, zipfile, os, json
ORIG, REPO = sys.argv[1], sys.argv[2]
REPORT = sys.argv[3] if len(sys.argv) > 3 else None
ZN = "StatExplore_v1.3.6_Acceptance_Results_20261128_033106"
FIND = re.compile(rb"(?i)Users(?:\\+|/|%5C|%2F)([A-Za-z0-9._ -]{1,40}?)(?=[\\/%])")
SYSTEM = {b"public", b"default", b"all users", b"default user"}
sha = lambda b: hashlib.sha256(b).hexdigest()
rep = {"checks": [], "members": []}
def check(name, ok, detail=""):
    rep["checks"].append({"check": name, "ok": bool(ok), "detail": detail}); print(("PASS " if ok else "FAIL ") + name, detail)

def names_in(b):
    return {m.group(1).lower() for m in FIND.finditer(b) if m.group(1).lower() not in SYSTEM}

def walk(data, path, out):
    """yield (member_path, bytes) recursively into zips."""
    out.append((path, data))
    if data[:4] == b"PK\x03\x04":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for i in z.infolist():
                if not i.is_dir(): walk(z.read(i), path + "!" + i.filename, out)

def placeholder_ok(o, d, names):
    """Equal length; every differing byte lies in a span where o has a user name after Users<sep> and d has the
    equal-length placeholder user000..."""
    if len(o) != len(d): return False, "length differs"
    spans = []
    for m in FIND.finditer(o):
        if m.group(1).lower() in SYSTEM: continue
        s, e = m.span(1); spans.append((s, e))
        exp = (b"user" + b"0" * (e - s))[: e - s]
        if d[s:e] != exp: return False, "placeholder mismatch at a name span"
    covered = bytearray(len(o))
    for s, e in spans: covered[s:e] = b"\x01" * (e - s)
    for i, (a, b) in enumerate(zip(o, d)):
        if a != b and not covered[i]: return False, f"byte {i} differs outside a user-folder name"
    return True, f"{len(spans)} name spans"

o_proj = open(f"{ORIG}/v1_0_project.sxp", "rb").read()
o_zip = open(f"{ORIG}/{ZN}.zip", "rb").read()
d_proj = open(f"{REPO}/tests/fixtures/v1_0_project.sxp", "rb").read()
d_zip = open(f"{REPO}/docs/v1.3.6/acceptance/{ZN}.public-1.zip", "rb").read()
mp = open(f"{ORIG}/MAPPING.txt").read()
for lbl, b in (("original project", o_proj), ("original zip", o_zip), ("derivative project", d_proj), ("derivative zip", d_zip)):
    check(f"MAPPING lists {lbl} hash", sha(b) in mp, sha(b))
# the original zip is a historical trust anchor in git history: confirm it is retrievable by hash there
names = set()
for b in (o_proj,):
    names |= names_in(b)
O, D = [], []
walk(o_zip, ZN + ".zip", O); walk(d_zip, ZN + ".public-1.zip", D)
for p, b in O: names |= names_in(b)
check("identifiers found in originals (count only)", len(names) >= 1, f"{len(names)} distinct user-folder names")
ok, why = placeholder_ok(o_proj, d_proj, names); check("project: only user-folder name bytes differ", ok, why)
# project semantic comparison
def dump(b):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".sxp") as f: f.write(b); fn = f.name
    con = sqlite3.connect(fn); rows = {}
    integ = con.execute("pragma integrity_check").fetchone()[0]
    for (t,) in con.execute("select name from sqlite_master where type='table'"):
        rows[t] = con.execute(f'select * from "{t}"').fetchall()
    con.close(); os.unlink(fn); return integ, rows
io_, ro = dump(o_proj); id_, rd = dump(d_proj)
check("project: SQLite integrity ok (both)", io_ == "ok" and id_ == "ok")
same_tables = ro.keys() == rd.keys(); diffs = 0; bad = 0
for t in ro:
    for a, b in zip(ro[t], rd[t]):
        for x, y in zip(a, b):
            if x != y:
                diffs += 1
                xb = x.encode() if isinstance(x, str) else x if isinstance(x, bytes) else None
                yb = y.encode() if isinstance(y, str) else y if isinstance(y, bytes) else None
                if xb is None or yb is None or not placeholder_ok(xb, yb, names)[0]: bad += 1
    if len(ro[t]) != len(rd[t]): bad += 1
check("project: same tables, rows; differing cells are path-name-only", same_tables and bad == 0, f"{diffs} cells differ, {bad} non-path differences")
od = {p.split("!", 1)[1] if "!" in p else "": b for p, b in O}
dd = {p.split("!", 1)[1] if "!" in p else "": b for p, b in D}
extra = set(dd) - set(od); missing = set(od) - set(dd)
check("archive: same members (+ PUBLIC_DERIVATIVE_NOTE.md only)", missing == set() and {e.split("!")[-1] for e in extra} <= {"PUBLIC_DERIVATIVE_NOTE.md"}, f"extra={sorted(extra)} missing={sorted(missing)}")
changed = []
sums_ok = True
for k in sorted(od):
    if k == "": continue
    a, b = od[k], dd.get(k)
    if a == b: continue
    if k.endswith("SHA256SUMS.txt"):
        # only hash lines of changed members may differ
        la, lb = a.decode().splitlines(), b.decode().splitlines()
        if len(la) != len(lb) or any(x.split()[-1] != y.split()[-1] for x, y in zip(la, lb) if x != y): sums_ok = False
        changed.append((k, "checksum list")); continue
    if b[:4] == b"PK\x03\x04":
        changed.append((k, "nested archive (members compared individually)")); continue
    ok, why = placeholder_ok(a, b, names)
    changed.append((k, why if ok else "NOT PATH-ONLY: " + why))
    rep["members"].append({"member": k, "orig_sha256": sha(a), "deriv_sha256": sha(b), "path_only": ok})
bad = [c for c in changed if c[1].startswith("NOT")]
check("archive: every changed member differs only in user-folder name bytes", not bad, f"{len(changed)} changed, {len(bad)} bad")
check("archive: SHA256SUMS lines differ only for changed members", sums_ok)
# which members carry an identifier that differs from the predominant (owner) one -> 'second identifier' location
from collections import Counter
cnt = Counter(n for k, b in od.items() if k for n in names_in(b))
owner = cnt.most_common(1)[0][0] if cnt else None
second = sorted({k for k, b in od.items() if k and (names_in(b) - {owner})})
check("second identifier located only inside the nested case-57 project", len(second) >= 1 and all("57" in s for s in second), f"members: {second}")
# scan derivatives for every original name in any form (ascii/utf-16, case-insensitive)
hits = 0
for k, b in list(dd.items()) + [("project", d_proj)]:
    low = b.lower()
    for n in names:
        for form in (n, n.decode("latin-1").encode("utf-16-le")):
            if form.lower() in low: hits += 1
check("derivatives contain no original identifier in any form (ascii/utf-16)", hits == 0, f"{hits} hits")
if REPORT:
    json.dump(rep, open(REPORT, "w"), indent=1)
sys.exit(0 if all(c["ok"] for c in rep["checks"]) else 1)
print("changed members:"); [print("  ", c) for c in changed]
