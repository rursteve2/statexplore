# PF106 — longitudinal reshape, inspector and centring (D03, D04)

Campaign per `docs/v1.6.0/binding/PF_ALLOCATION.md` (PF106). Synthetic data only.

| File | Content |
|---|---|
| `gen_pf106.py` | generator, numpy `default_rng(106)`; `python -I gen_pf106.py .` |
| `long.csv` | 300 persons (`pid` = site + local id; `local_id` 1–30 REUSED in each of 10 sites), planned visits 1–5 at days 0/30/90/180/365 with ±3-day jitter (`day`, ISO `date`, origin 2025-01-01); ~10 % visits structurally absent (no row), ~8 % missing `y` (row present); `x` for centring (~5 % missing); `S10-30` has one row (singleton) |
| `long_dups.csv` | `long.csv` + 3 duplicate (pid, visit) cells with a different `y` |
| `crossed.csv` | rater × target design with 3 disconnected components (sizes 2, 7, 7) |
| `oracle_pf106.py` | independent oracle in pure Python (no pandas, no numpy, no statexplore) |
| `expected_wide.csv` | long → wide of `y` by `pid` × `visit` (person order of first appearance; empty = missing or absent) |
| `expected_absent.json` | the structurally absent (pid, visit) cells |
| `expected_inspect.json` | key, schedule, duplicate and component counts |
| `expected_center.csv` | person means, within / between components and both grand means, for eligibility "all" and "visit ≤ 3" |

Expected files were produced by `oracle_pf106.py` on 2026-12-14 before any D03 / D04 application code ran against
this campaign. Tolerances: EXACT for keys, counts, ids, cells; CF for centred values (|a − o| ≤ 1e-10·max(1, |o|)).
