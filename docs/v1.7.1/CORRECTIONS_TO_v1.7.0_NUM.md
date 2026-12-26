# Append-only corrections to v1.7.0 numerical statements (WS num, v1.7.1)

The v1.7.0 files stay unchanged; this note is to be read with them.

1. **RMSEA sample size under WLSMV.** `docs/v1.7.0/WS_CFA_NOTES.md` (review round 1, WLSMV source reading) and
   `tools/oracle170/case_b04_d03.py` (`wlsmv_lavaan`) state that the standard and scaled WLSMV RMSEA use N, as in
   sqrt(max((X2 / N) / df - 1 / N, 0)). Correct: lavaan 0.7-4 uses N - G there (total cases minus number of groups,
   `lav_inspect_ntotal`), consistent with its statistic sum (n_g - 1) e'We; only the robust (catML) RMSEA uses N. The values the
   application shows were and are right; the v1.7.0 comparison (N = 1200, one group) could not see the difference because it is
   below its tolerance of 1e-5. The v1.7.0 reference `rmsea` / `rmsea_scaled` of `lavaan_wlsmv_observed_bread` in
   `b04_ordinal.json` is therefore the N variant.
2. **Robust indices of multigroup WLSMV fits.** v1.7.0 reported robust CFI, TLI, NNFI and RNI for WLSMV fits with several groups
   as lavaan returns them ("R-replay verified only"). They are not correct for more than one group (WS_NUM_NOTES.md, NUM-1).
