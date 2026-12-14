"""Generator of expected_r2_decimal.json for tests/test_v151_pool2.py (pooling review follow-ups SX151-POOL-R2-1/-2):
60-digit Decimal incomplete-beta oracle (oracle_decimal.py in this folder), no application code, no randomness.
Run: python -I gen_expected_r2.py expected_r2_decimal.json   (stdlib only)"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import oracle_decimal as O  # noqa: E402

# R2-1: F tail between 1e-280 and 1e-200 (scipy fdtrc returns 0 or is off by up to 4e-4 relative in log p below
# ~1e-250); the inputs were picked from a scan where the double tail function was wrong, plus the reviewer's cases
F_SWITCH = [(18.994420430904444, 79.14493869587903, 93946.88139290085), (40.54085750420068, 72.0, 1235.3261817579287),
            (38.578276541466785, 40.0, 1e4), (36.79514616353942, 40.0, 3e4), (37.69858569541215, 50.0, 3e3),
            (31.67897768285418, 50.0, 1e4), (32.28358520335194, 60.0, 3e3), (25.332818908765756, 60.0, 93946.9),
            (48.484030836729644, 72.0, 1e3), (41.075308681754265, 72.0, 1235.3), (27.7385040802455, 72.0, 3e3),
            (23.164546866027152, 72.0, 1e4)]
F_SWITCH += [(x, 79.14493869587903, 93946.88139290085) for x in (14.0, 15.0, 16.0, 17.0, 18.0, 20.0, 22.0)]
# R2-2: df near 0 with a statistic whose double tail function underflows falsely (z^2 or d1 x beyond the double range)
T_TINY = [(2.3713737056616553e249, d) for d in (0.001, 0.01, 0.02, 0.05, 0.07)] + [(1e200, 0.005), (1.7e308, 0.03)]
F_TINY = [(1.7976931348623157e308, 3.0, d2) for d2 in (0.001, 0.01, 0.05)] + [(1e300, 1.0, 0.002)]

out = {"generator": "gen_expected_r2.py (oracle_decimal.py)", "f_switch": [], "t_tiny_df": [], "f_tiny_df2": []}
for x, d1, d2 in F_SWITCH:
    out["f_switch"].append({"x": x, "d1": d1, "d2": d2, "log_sf": str(O.log_sf_f(x, d1, d2))})
for z, df in T_TINY:
    out["t_tiny_df"].append({"z": z, "df": df, "log_sf": str(O.log_sf_t(z, df))})
for x, d1, d2 in F_TINY:
    out["f_tiny_df2"].append({"x": x, "d1": d1, "d2": d2, "log_sf": str(O.log_sf_f(x, d1, d2))})
Path(sys.argv[1]).write_text(json.dumps(out, indent=1), "utf-8")
