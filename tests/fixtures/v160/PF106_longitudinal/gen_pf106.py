"""PF106 generator (seed 106): long panel for D03 reshape / inspector and D04 centring.

Run: python -I gen_pf106.py <out_dir>. numpy only; never imports statexplore. Writes long.csv, long_dups.csv,
crossed.csv (bytes, LF)."""
import datetime as dt
import sys
from pathlib import Path

import numpy as np

SEED = 106
PLANNED = [0, 30, 90, 180, 365]


def fmt(v):
    return "" if v is None or (isinstance(v, float) and np.isnan(v)) else repr(float(v))


def main(out: Path) -> None:
    rng = np.random.default_rng(SEED)
    rows = []
    origin = dt.date(2025, 1, 1)
    for s in range(1, 11):
        for local in range(1, 31):
            site, pid = f"S{s:02d}", f"S{s:02d}-{local}"
            u, xm = rng.normal(scale=5), rng.normal(10, 2)
            visits = [1] if (s, local) == (10, 30) else [1] + [v for v in range(2, 6) if rng.random() > 0.1]
            for v in visits:
                day = PLANNED[v - 1] + (0 if v == 1 else int(rng.integers(-3, 4)))
                y = 50 + u + 0.02 * day + rng.normal()
                if rng.random() < 0.08:
                    y = float("nan")                          # missing visit: row present, value missing
                x = xm + rng.normal()
                if rng.random() < 0.05:
                    x = float("nan")
                date = (origin + dt.timedelta(days=day)).isoformat()
                rows.append([site, str(local), pid, str(v), str(day), date, fmt(round(y, 6)), fmt(round(x, 6))])
    head = "site,local_id,pid,visit,day,date,y,x"
    text = head + "\n" + "".join(",".join(r) + "\n" for r in rows)
    (out / "long.csv").write_bytes(text.encode("utf-8"))
    dups = list(rows)
    for i in (3, 40, 77):                                     # duplicate (person, visit) cells with another value
        r = list(rows[i])
        r[6] = fmt(round(float(r[6] or 0) + 1.5, 6))
        dups.append(r)
    (out / "long_dups.csv").write_bytes((head + "\n" + "".join(",".join(r) + "\n" for r in dups)).encode("utf-8"))
    cross = []
    for a, b in [(r, t) for r in ("R1", "R2", "R3") for t in ("T1", "T2", "T3", "T4")] + \
                [(r, t) for r in ("R4", "R5", "R6") for t in ("T5", "T6", "T7")] + [("R6", "T8"), ("R7", "T9")]:
        cross.append(f"{a},{b},{rng.integers(1, 6)}")
    (out / "crossed.csv").write_bytes(("rater,target,score\n" + "\n".join(cross) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "."))
