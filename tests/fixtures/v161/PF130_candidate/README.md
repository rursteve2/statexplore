# PF130 - integrated candidate qualification (X04, G01-G08)

Appended in Permanent Fixtures v0.19.0 (StatExplore v1.6.1, owner decision OWN-161-01). PF v0.18.0 listed PF130 as
ABSENT (OWN-160-25). **Status: PENDING_CANDIDATE** (`STATUS.json`). This folder is a skeleton: no v1.6.1 candidate
existed when v0.19.0 was assembled, so it holds NO gate result (none fabricated).

PF130's evidence is candidate-specific (handoff 10: portable hash, ATA, timing, offline per PERF_OFFLINE_PROTOCOL.md).
At freeze, after the gates have run on the FROZEN candidate, the integrator binds that evidence:

    python -I bind_pf130.py --label v1.6.1-<candidate> --portable <portable zip> --expect-portable-sha256 <pinned hex>
        --gate ata=<ATA / runner result folder> --gate timing=<matched-session records> --gate offline=<offline records>
        [--gate sor=<suite-of-record reconciliation>] --note "<free text>"

The binder copies the files byte for byte into a NEW folder `bound_<label>/` with `BINDING.json` (portable SHA-256,
per gate EVIDENCE_PRESENT with file digests or ABSENT) and `SHA256SUMS.txt`. It refuses a portable whose SHA-256 differs
from the pinned value, an existing label, and text evidence with a user-profile path. It never runs a gate and never
writes a verdict of its own: the gate verdicts are those recorded in the bound files. The existing members of this
folder are never modified; the bound folder is appended in the next PF version (a new PF hash, no candidate rebuild:
PF is not in the portable).

| File | Role |
|---|---|
| `README.md`, `contract.json` | campaign description, evidence list, tiers, privacy rule |
| `STATUS.json` | PENDING_CANDIDATE (v0.19.0) |
| `bind_pf130.py` | the binder (tested in `tests/test_v161_pf019.py`) |
| `SHA256SUMS.txt` | file digests |
