"""V15-PF15 synthetic data generators (seeded, no personal data). Data dictionary: tests/fixtures/v150/V15-PF15/README.md.

Column names deliberately include non-syntactic and Unicode names ("score (pre)", "log(x)", "grp:a", "Größe",
'say "hi"', "back`tick") so every route is exercised with safe quoting / alias mapping."""
from __future__ import annotations

import numpy as np
import pandas as pd

Y, Y2, G2, G3, X, Z = "score (pre)", "score_post", "grp:a", "Größe", "log(x)", "back`tick"
Q = 'say "hi"'


def basic(seed: int = 1501, n: int = 90) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    g2 = rng.choice(["control", "therapy é"], n)
    g3 = rng.choice(["small", "medium", "large"], n)
    x = rng.normal(0, 1, n)
    z = rng.normal(5, 2, n)
    y = 50 + 4 * (g2 == "therapy é") + 2 * x + 0.5 * z + rng.normal(0, 6, n) + np.where(g3 == "large", 3, 0)
    y2 = y + rng.normal(1.5, 3, n)
    lin = -0.5 + 0.8 * x + 0.6 * (g2 == "therapy é")
    ev = np.where(rng.random(n) < 1 / (1 + np.exp(-lin)), "event", "none")
    lat = 0.9 * x + 0.5 * (g2 == "therapy é") + rng.logistic(0, 1, n)
    ordv = np.digitize(lat, [-1.0, 0.2, 1.3]) + 1            # 1..4 (labelled in the importer as codes)
    mult = np.array(["bus", "car", "bike"])[np.argmax(np.c_[np.zeros(n), 0.7 * x + rng.gumbel(size=n),
                                                            -0.4 * x + 0.3 + rng.gumbel(size=n)] + rng.gumbel(size=(n, 3)) * 0, axis=1)]
    days = rng.uniform(5, 30, n)
    cnt = rng.poisson(days * np.exp(-2.5 + 0.3 * x + 0.4 * (g2 == "therapy é")))
    nb = rng.negative_binomial(2, 2 / (2 + days * np.exp(-2.5 + 0.3 * x)))
    cost = rng.gamma(2.0, np.exp(3 + 0.2 * x) / 2.0)
    b1, b2, b3 = (np.where(rng.random(n) < p, "yes", "no") for p in (0.3, 0.45, 0.6))
    df = pd.DataFrame({Y: y.round(3), Y2: y2.round(3), G2: g2, G3: g3, X: x.round(4), Z: z.round(3), "event": ev,
                       "rating": ordv, "travel": mult, "days": days.round(2), "falls": cnt, "nb_count": nb,
                       "cost": cost.round(3), "b1": b1, "b2": b2, "b3": b3, Q: rng.normal(10, 2, n).round(3)})
    df.loc[[3, 17], Y] = np.nan
    df.loc[[8], X] = np.nan
    return df


def long(seed: int = 1502, n_id: int = 40, times=(0, 1, 2, 3)) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(1, n_id + 1):
        grp = "new" if i % 2 else "usual"
        b0, b1 = rng.normal(0, 1.2), rng.normal(0, 0.3)
        for t in times:
            mu = 6 + b0 + (-0.3 + b1) * t - 0.4 * t * (grp == "new")
            yv = mu + rng.normal(0, 0.8)
            rows.append({"patient id": f"P{i:02d}", "time": t, "arm": grp, "pain": round(yv, 3),
                         "high_pain": "high" if yv > 5.5 else "low",
                         "comfort": int(np.clip(np.digitize(-yv + 6 + rng.logistic(0, 0.6), [-1.5, 0, 1.5]) + 1, 1, 4)),
                         "cond": ["A", "B", "C", "D"][t]})
    return pd.DataFrame(rows)


def survey(seed: int = 1503, n: int = 240) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    stratum = np.repeat(np.arange(1, 5), n // 4)
    psu = np.repeat(np.arange(1, 25), n // 24)
    w = rng.uniform(50, 150, n).round(2)
    age = rng.uniform(18, 80, n).round(1)
    sex = rng.choice(["female", "male"], n)
    bmi = (22 + 0.05 * age + 1.0 * (sex == "male") + rng.normal(0, 3, n)).round(2)
    obese = np.where(bmi > 26, "yes", "no")
    rw = {f"rw{k}": (w * rng.uniform(0.5, 1.5, n)).round(2) for k in range(1, 9)}
    return pd.DataFrame({"stratum": stratum, "psu": psu, "wt": w, "age": age, "sex": sex, "bmi": bmi,
                         "obese": obese, **rw})
