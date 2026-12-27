"""Inputs for the independent v1.8.0 references. All data are invented.

Usage: python make_inputs.py <handoff folder> <output folder: tests/fixtures/v180>
Copies the handoff fixtures and results byte for byte, writes the new FX180-* inputs and SHA256SUMS.
No random numbers from a library: a small integer generator keeps the files identical everywhere.
"""
import csv
import hashlib
import io
import math
import shutil
import sys
from pathlib import Path

HAND, OUT = Path(sys.argv[1]), Path(sys.argv[2])
INP, REF = OUT / "inputs", OUT / "reference" / "handoff"
COUNT = "study cohort setting event_T total_T event_C total_C days"


def text(header, rows):
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(header.split())
    w.writerows(rows)
    return s.getvalue().encode("utf-8")


def save(name, header, rows):
    (INP / f"FX180-{name}.csv").write_bytes(text(header, rows))


def base(name):
    with (HAND / "fixtures" / f"{name}.csv").open(encoding="utf-8-sig") as f:
        return [list(r.values()) for r in csv.DictReader(f)]


def scale_rows(k):
    """k invented mean differences: exact two-decimal values from a linear congruential sequence."""
    x, rows = 20261227, []
    for i in range(1, k + 1):
        u = []
        for _ in range(4):
            x = (1103515245 * x + 12345) % 2**31
            u.append((x >> 8) % 1000)
        yi = 20 + (u[0] + u[1] + u[2] - 1498) // 20     # hundredths; roughly bell shaped
        rows.append([f"S{i:05}", f"{yi / 100:.2f}", f"{(8 + u[3] % 40) / 100:.2f}", i % 7 - 3])
    return rows


def main():
    for d in (INP, REF):
        d.mkdir(parents=True, exist_ok=True)
    for f in sorted((HAND / "fixtures").glob("*.csv")):
        shutil.copyfile(f, INP / f.name)
    for n in ("effects.csv", "egger.csv", "historical.csv", "leave_one_out.csv", "mh.csv", "pools.csv", "reference.json"):
        shutil.copyfile(HAND / "results" / n, REF / n)
    R = base("restraints")

    def first(a, n, c, m):
        return [[*R[0][:3], a, n, c, m, 30]] + R[1:]

    # B: sparse data
    save("all_event_arm", COUNT, first(90, 90, 40, 95))         # RR defined, OR not
    save("all_vs_none", COUNT, first(90, 90, 0, 95))            # RD variance 0
    save("zero_comparator", COUNT, first(12, 90, 0, 95))
    save("sparse_mixed", COUNT, [
        ["Unit-01", "K1", "Acute", 0, 40, 5, 42, 30], ["Unit-02", "K2", "General", 6, 55, 0, 50, 30],
        ["Unit-03", "K3", "Acute", 0, 30, 0, 31, 30], ["Unit-04", "K4", "General", 25, 25, 24, 24, 30],
        ["Unit-05", "K5", "Acute", 20, 20, 0, 21, 30], ["Unit-06", "K6", "General", 18, 18, 12, 19, 30],
        ["Unit-07", "K7", "Acute", 9, 60, 15, 61, 30], ["Unit-08", "K8", "General", 14, 75, 16, 74, 30],
        ["Unit-09", "K9", "Acute", 7, 48, 13, 50, 30], ["Unit-10", "K10", "General", 21, 90, 26, 88, 30]])
    save("mh_no_comparator_events", COUNT, [["U1", "K1", "Acute", 3, 40, 0, 41, 30], ["U2", "K2", "Acute", 2, 50, 0, 52, 30], ["U3", "K3", "Acute", 0, 30, 0, 30, 30]])
    save("mh_no_treated_events", COUNT, [["U1", "K1", "Acute", 0, 40, 4, 41, 30], ["U2", "K2", "Acute", 0, 50, 1, 52, 30]])
    save("mh_or_only_refused", COUNT, [["U1", "K1", "Acute", 40, 40, 30, 41, 30], ["U2", "K2", "Acute", 50, 50, 37, 52, 30]])
    save("all_double_zero", COUNT, [["U1", "K1", "Acute", 0, 40, 0, 41, 30], ["U2", "K2", "Acute", 0, 50, 0, 52, 30]])
    save("large_counts", COUNT, [["U1", "K1", "Acute", 61000, 150000, 65000, 151000, 30], ["U2", "K2", "Acute", 90000, 260000, 91000, 255000, 30], ["U3", "K3", "Acute", 48000, 99000, 51000, 98000, 30]])
    # B: exact J, degrees of freedom 2, 3, 5, 10, 58, 998, 99,998 and 999,998
    save("smd_df", "study mean_T sd_T n_T mean_C sd_C n_C", [
        [f"J{i}", m, s, n, c, t, r] for i, (m, s, n, c, t, r) in enumerate([
            (12, 3, 2, 9, 4, 2), (12, 3, 2, 9, 4, 3), (11, 3, 4, 9, 4, 3), (11, 3, 6, 9, 4, 6), (10.5, 3, 30, 9, 4, 30),
            (10.2, 3, 500, 9, 4, 500), (10.1, 3, 50000, 9, 4, 50000), (10.1, 3, 500000, 9, 4, 500000), (13, 3, 50000, 9, 4, 50000), (13, 3, 500000, 9, 4, 500000)], 1)])
    # D: raw mean differences, eligible for the asymmetry regression
    save("md12", "study mean_T sd_T n_T mean_C sd_C n_C", [[f"M{i:02}", *r] for i, r in enumerate([
        (20.1, 4.0, 42, 21.0, 5.0, 40), (13.4, 2.2, 137, 13.9, 3.1, 131), (18.0, 6.0, 55, 19.2, 6.1, 60), (19.0, 5.0, 31, 21.1, 5.2, 30),
        (22.5, 4.4, 18, 25.4, 4.9, 17), (15.2, 3.3, 210, 15.4, 3.6, 205), (17.7, 5.5, 25, 20.6, 5.1, 26), (21.3, 4.8, 64, 21.9, 4.6, 66),
        (16.6, 3.9, 90, 17.7, 4.2, 88), (20.8, 6.2, 20, 23.0, 5.9, 21), (14.9, 2.9, 160, 14.8, 3.0, 158), (18.8, 5.1, 34, 21.2, 5.4, 33)], 1)])
    # B: interval conversion. Values are text: trailing zeros count.
    save("ci_conversion", "id scale level estimate lower upper", [r.split() for r in """
D95-full difference 95 0.2 0.0040036015459946 0.3959963984540054
D90-full difference 90 0.2 0.0355146373048527 0.3644853626951473
D99-full difference 99 0.2 -0.0575829303548901 0.4575829303548901
R95-full ratio 95 2 1.644030390396778 2.433045047929206
R90-full ratio 90 2 1.696660348241673 2.357572630341354
R99-full ratio 99 2 1.545835050661770 2.587598203500176
R95-rounded ratio 95 0.71 0.56 0.90
D95-rounded difference 95 -0.06 -0.10 -0.03
R90-rounded ratio 90 1.32 1.05 1.67
R99-rounded ratio 99 0.55 0.31 0.98
R95-asym-2digits ratio 95 1.80 1.10 3.20
R95-asym-1digit ratio 95 1.8 1.1 3.2
R95-asym-clear ratio 95 2.00 1.00 4.50
D95-limit-on difference 95 0.49 0.10 0.90
D95-limit-over difference 95 0.48 0.10 0.90
D95-mixed-digits difference 95 0.5 0.12 0.9
D95-mixed-over difference 95 0.4 0.12 0.90
D95-ratio-as-difference difference 95 2.00 1.00 4.00
R95-ratio-right-scale ratio 95 2.00 1.00 4.00
D95-integers difference 95 12 5 20
D95-integers-over difference 95 11 5 20
D95-coarse difference 95 0.1 0.1 0.2
D95-reversed difference 95 0.5 0.9 0.1
D95-equal-limits difference 95 0.5 0.5 0.5
D95-outside difference 95 1.0 0.1 0.9
R95-zero-lower ratio 95 0.50 0.00 1.10
R95-negative-lower ratio 95 0.50 -0.10 1.10
D-level-0 difference 0 0.50 0.10 0.90
D-level-100 difference 100 0.50 0.10 0.90
D95-no-estimate difference 95 NA 0.10 0.90
""".strip().splitlines()])
    p = INP / "FX180-ci_conversion.csv"
    p.write_bytes(p.read_bytes().replace(b",NA,", b",,"))
    # C: pooling boundaries
    G = "study yi vi"
    save("k5", "study yi se", [["P1", "0.10", "0.10"], ["P2", "0.45", "0.12"], ["P3", "-0.05", "0.15"], ["P4", "0.60", "0.11"], ["P5", "0.25", "0.20"]])
    save("k4", "study yi se", [["P1", "0.10", "0.10"], ["P2", "0.45", "0.12"], ["P3", "-0.05", "0.15"], ["P4", "0.60", "0.11"]])
    save("k3", "study yi se", [["P1", "0.10", "0.10"], ["P2", "0.45", "0.12"], ["P3", "-0.05", "0.15"]])
    save("tau_zero", "study yi se", [["T1", "0.20", "0.10"], ["T2", "0.26", "0.12"], ["T3", "0.15", "0.15"], ["T4", "0.24", "0.11"], ["T5", "0.18", "0.20"], ["T6", "0.22", "0.14"]])
    save("score_zero", G, [["B1", "-0.1", "0.02"], ["B2", "0.1", "0.02"]])
    # restricted likelihoods with two separate peaks; the higher one is named
    save("peaks_interior_over_zero", "study yi se", [["W1", "1.16", "0.33"], ["W2", "0.03", "0.02"], ["W3", "0.17", "0.96"], ["W4", "0.03", "0.02"]])
    save("peaks_zero_over_interior", "study yi se", [["W1", "0.35", "0.02"], ["W2", "-0.36", "0.51"], ["W3", "0.41", "0.04"], ["W4", "-0.79", "0.34"], ["W5", "0.33", "0.03"]])
    save("peaks_right_higher", "study yi se", [["W1", "-0.32", "0.02"], ["W2", "-0.28", "0.03"], ["W3", "-1.68", "0.42"]])
    save("peaks_left_higher", "study yi se", [["W1", "-0.32", "0.03"], ["W2", "1.07", "1.18"], ["W3", "0.83", "0.44"], ["W4", "-0.37", "0.03"], ["W5", "0.07", "0.70"]])
    for name, ys in (("same", "0.3 0.3 0.3"), ("null", "0 0 0"), ("cancel", "-0.2 0.2")):
        save(name, "study yi se", [[f"E{i}", y, "0.1"] for i, y in enumerate(ys.split(), 1)])
    save("tail_common", "study yi se", [["L1", "0.50", "0.010"], ["L2", "0.52", "0.012"], ["L3", "0.51", "0.011"], ["L4", "0.50", "0.009"]])
    save("tail_q", "study yi se", [["Q1", "-3.0", "0.05"], ["Q2", "0.0", "0.06"], ["Q3", "2.5", "0.05"], ["Q4", "4.0", "0.07"]])
    save("overflow_ratio", "study yi se", [["O1", "800", "0.5"], ["O2", "801", "0.6"], ["O3", "799.5", "0.4"]])
    save("underflow_ratio", "study yi se", [["O1", "-800", "0.5"], ["O2", "-801", "0.6"], ["O3", "-799.5", "0.4"]])
    save("se_square_underflow", "study yi se", [["O1", "0.1", "1e-170"], ["O2", "0.2", "0.1"], ["O3", "0.3", "0.1"]])
    save("se_square_overflow", "study yi se", [["O1", "0.1", "1e170"], ["O2", "0.2", "0.1"], ["O3", "0.3", "0.1"]])
    # D: moderators
    GEN = base("generic")
    save("moderator_missing_1", "study yi se moderator", [r if i != 4 else [*r[:3], ""] for i, r in enumerate(GEN)])
    save("moderator_missing_3", "study yi se moderator", [r if i not in (1, 4, 9) else [*r[:3], ""] for i, r in enumerate(GEN)])
    save("moderator_constant_after", "study yi se moderator", [[*r[:3], "" if i == 0 else 2] for i, r in enumerate(GEN)])
    ys = "0.12 0.31 -0.04 0.22 0.41 0.18 0.05 0.29 0.35 0.62 0.48 0.27 0.71 0.55 0.39 0.66 -0.10 0.08 0.21 -0.22 0.15 0.02 0.33 -0.07".split()
    ss = "0.10 0.14 0.09 0.17 0.12 0.20 0.11 0.15 0.13 0.16 0.10 0.12 0.18 0.14 0.11 0.19 0.12 0.10 0.15 0.13 0.17 0.09 0.20 0.14".split()
    grp = ["Home"] * 8 + ["Hospital"] * 8 + ["Clinic"] * 8
    G24 = [[f"C{i + 1:02}", y, s, g] for i, (y, s, g) in enumerate(zip(ys, ss, grp))]
    save("three_groups", "study yi se group", G24)
    save("three_groups_19", "study yi se group", G24[:19])                       # below 20 studies for two coefficients
    save("two_groups_missing", "study yi se group", [[*r[:3], "" if i in (3, 12) else r[3]] for i, r in enumerate(G24[:16])])
    one = [[*r[:3], "Home"] for r in G24[:11]] + [[*G24[16][:3], "Clinic"]]
    save("group_of_one", "study yi se group", one)                               # Clinic has one study
    save("group_of_one_after", "study yi se group", one + [[*G24[17][:3], ""]])  # one label missing: one study is left
    # A: dependence. Neutral column names; the mapping belongs to the program under test.
    save("repeat_reports", "report study cohort doi timepoint_days event_T total_T event_C total_C", [
        ["R1", "Oak", "K1", "10.5555/invented.1", 30, 12, 90, 21, 95], ["R2", "Oak", "K1", "10.5555/invented.1", 90, 19, 88, 30, 92],
        ["R3", "Elm", "K2", "10.5555/invented.2", 30, 18, 110, 24, 112], ["R4", "Elm follow-up", "K2", "10.5555/invented.3", 30, 18, 110, 24, 112],
        ["R5", "Ash", "K3", "10.5555/invented.4", 30, 7, 80, 16, 86], ["R6", "Fir", "K4", "10.5555/invented.4", 30, 23, 125, 21, 120],
        ["R7", "Yew", "K5", "", 30, 11, 101, 25, 100]])
    save("paired", "study cohort design event_T total_T event_C total_C", [["Pair-1", "K1", "paired", 14, 60, 22, 60], ["Pair-2", "K2", "parallel", 18, 110, 24, 112], ["Pair-3", "K3", "parallel", 7, 80, 16, 86]])
    def logrr(i, factor=1.0):
        a, n, c, m = map(int, R[i][3:7])
        return f"{math.log(a * m / (c * n)):.6f}", f"{math.sqrt((1 / a - 1 / n + 1 / c - 1 / m) * factor):.6f}"

    save("paired_adjusted", "study cohort design yi se", [["Pair-1", "K1", "paired_adjusted", "-0.451985", "0.241000"],
         ["Pair-2", "K2", "parallel", *logrr(1)], ["Pair-3", "K3", "parallel", *logrr(2)]])
    # Ward-01 as in Z12: SE of independent participants x sqrt(1 + (19 - 1) x 0.05), that is x sqrt(1.9)
    save("cluster_adjusted", "study cohort design yi se", [[R[i][0], R[i][1], "parallel" if i else "cluster_adjusted", *logrr(i, 1 if i else 1.9)] for i in range(12)])
    save("scale_1000", "study yi se moderator", scale_rows(1000))
    ten = text("study yi se moderator", scale_rows(10000))
    if len(sys.argv) > 3:                                                        # optional: write the 10,000 rows elsewhere
        Path(sys.argv[3]).write_bytes(ten)
    names = sorted(p for p in INP.glob("*.csv"))
    (INP / "SHA256SUMS").write_bytes("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in names).encode())
    print(len(names), "inputs; scale_10000 sha256", hashlib.sha256(ten).hexdigest(), len(ten), "bytes")


main()
