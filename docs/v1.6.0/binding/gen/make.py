import csv, sys, collections, re
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import roster_a, roster_b
rows = roster_a.ROWS
ids = [r[0] for r in rows]
dup = [k for k, v in collections.Counter(ids).items() if v > 1]
assert not dup, dup
fams = [l.split(',')[0] for l in open('/mnt/e/sx_v160_work/in/08_Method_and_Capability_Coverage_Matrix.csv', encoding='utf-8').read().splitlines()[1:]]
matrix = {r['requirement_id']: r for r in csv.DictReader(open('/mnt/e/sx_v160_work/in/08_Method_and_Capability_Coverage_Matrix.csv', encoding='utf-8'))}
assert len(matrix) == 84
covered = set()
out = []
for r in rows:
    fam = r[0].split('.')[0]
    assert fam in matrix, r[0]
    assert r[1] == matrix[fam]['scope'] or fam.startswith('G'), (r[0], r[1], matrix[fam]['scope'])
    covered.add(fam)
    disp = r[6]
    pdisp = disp + (f" ({r[7]})" if disp == "REFUSE_WITH_REASON" else "")
    out.append(dict(route_id=r[0], family_id=fam, scope=r[1], configuration=r[2], estimand=r[3], primary_r_implementation=r[4], independent_oracle_plan=r[5], planned_disposition=pdisp, refusal_or_flag_id=r[7], gui_surface=r[8], workstream=r[9], pf_campaign=r[10]))
missing = set(matrix) - covered
assert not missing, missing
# output next to gen/ (was the bind worktree's absolute path; infra2 made it relative so any worktree regenerates its own copy)
OUT = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))), 'ROUTE_ROSTER.csv')
w = csv.DictWriter(open(OUT, 'w', encoding='utf-8', newline=''), fieldnames=list(out[0]))
w.writeheader(); w.writerows(out)
c = collections.Counter
print('rows', len(out), 'families', len(covered))
print('disp', c(r['planned_disposition'].split(' ')[0] for r in out))
print('scope', c(r['scope'] for r in out))
print('scope x disp', c((r['scope'], r['planned_disposition'].split(' ')[0]) for r in out))
print('ws', sorted(c(r['workstream'] for r in out).items()))
print('ws x disp', sorted(c((r['workstream'], r['planned_disposition'].split(' ')[0]) for r in out).items()))
print('fam counts', dict(c(r['family_id'] for r in out)))
