# PF105 — scale scoring and derived-variable lineage (D01, D02)

Campaign per `docs/v1.6.0/binding/PF_ALLOCATION.md` (PF105). Synthetic data only.

| File | Content |
|---|---|
| `gen_pf105.py` | generator, numpy `default_rng(105)`; `python -I gen_pf105.py .` |
| `data.csv` | 240 respondents: `pid`, `employed`, Likert items `q01`–`q12` (1–5; `q03`, `q07`, `q10` reverse-keyed), `q13` (constant 3: zero variance). `9` in `q11`/`q12` = structurally not applicable. Planted rows: 0–2 zero answered; 3 (`q01`=6), 4 (`q05`=0), 5 (`q08`=7) out of range; 6 / 7 exactly 9 / 8 answered; 8 / 9 subscale A exactly 3 / 2 answered; 10 / 11 B structural with 4 / 3 answered; 12 structural `q11` only. |
| `ordinal.csv` | text items `o1` (category ids `"1"`, `"2"`, `"3"`, `"10"`; row 20 undeclared `"x"`), `o2` (`"né"` NFC, `"ok"`, `"bad"`; row 21 the NFD spelling `"né"`, a DISTINCT id). Empty = missing. |
| `definitions.json` | 8 declared scale definitions (D1–D6 numeric, O1/O2 ordinal maps): rules, ranges, reverse items, weights, structural rule |
| `adverse_names.json` | reserved / colliding / numeric-looking / NFD / free-formula names |
| `oracle_pf105.py` | independent hand scoring (pure Python, no numpy, no statexplore) |
| `expected_scores.csv` | per definition and row: k, k_i, a_i, counts and item lists by class, score (`repr` of the double) or reason |
| `expected_reverse.csv` | `q03` reversed with the declared range (6 − x) |
| `expected_flags.json` | zero-variance / all-missing items, zero-answered rows, scored counts |
| `expected_digests.json` | `sx-lineage-digest/1` of the q01–q06 sources, the D5 output and the ordinal columns |

Expected files were produced by `oracle_pf105.py` (Python 3.11.1, numpy 2.4.6 for the generator) on 2026-12-14
**before** any application code for D01/D02 existed on this branch.

**Digest layout `sx-lineage-digest/1`** (SHA-256): `b"sx-lineage-digest/1\n"`, `<q` row count, `<q` row ids; per
column `b"C" + name + b"\n"`; numeric: `b"N"` + null bitmap (MSB-first bytes, zero padded) + `<d` values with nulls as
0.0; text: `b"T"` + per value `0x00` (missing) or `0x01` + `<I` UTF-8 length + UTF-8 bytes.

Tolerances (CONTRACTS §0.1): EXACT for counts, ids, reasons, flags, digests; CF for scores
(|a − o| ≤ 1e-10·max(1, |o|)).
