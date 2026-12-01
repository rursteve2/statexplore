# Gate ledger — initial state

| Gate | Status | Evidence / acceptance |
|---|---|---|
| ATA-G0 | Accepted baseline | alpha.2 owner approval |
| ATA-G1 | OPEN | exact contracts; GEE adoption pending |
| ATA-G2 | OPEN | complete applicable negative controls |
| ATA-G3 | PARTIAL | owner online/offline initial frozen pilot; broader scope pending |
| ATA-G4 | OPEN | actual workflow and inherited trace |
| ATA-G5 | PARTIAL | offline current machine passed; remaining GUI/installed/performance as applicable |
| ATA-G6 | OPEN | independent review and owner acceptance required |

For A, B, C, D and final release create a separate G0–G6 table; all future gates NOT_RUN until authorized. Each gate lists exact scope, candidate hashes, mandatory inventory, outcomes, exceptions, raw evidence and independent/owner decision. Zero open P0–P2, cosmetic P3 only with explicit owner approval; mandatory missing evidence HOLD. Record per-group rounds and two final consecutive qualification rounds. Fable internal review does not equal G5 external independent audit or G6 owner approval.

## W0 closure — qa.ata.4 (candidate 6023e47 (controller = 18656d4), kit fb7f9022…, QA exe 350609a0… unchanged)

| Gate | Status | Evidence / scope |
|---|---|---|
| ATA-G0 | Accepted baseline | alpha.2 1e6b388 (owner) |
| ATA-G1 | Internally verified | ATA-CONTRACT-1.3 unchanged (7d3f0337…); 634 checks + PF034C 30 + 55 anchors; Q01/Q03/Q04 preserved |
| ATA-G2 | Internally verified | NC01–22 + XVER-00..07, adapter suite 155/155 (18656d4), 156/156 (6023e47) (3.11, 3.13, frozen reviewers) |
| ATA-G3 | Internally verified (developer PC) | owner-path dry run of the fresh QA4 kit: 9/9 as expected; owner offline run pending |
| ATA-G4 | Internally verified within scope | A3 real display 8/8; A2 via inherited suite (unchanged app); impacted app tests 51/51 |
| ATA-G5 | PENDING | external independent review (R10) |
| ATA-G6 | PENDING | owner acceptance (R11) |

## W0 closure — qa.ata.5 (candidate 1907845, kit 8b54a3c3…, QA exe 350609a0… unchanged; directive SX-REV4-W0W1-02)

| Gate | Status | Evidence / scope |
|---|---|---|
| ATA-G0 | Accepted baseline | alpha.2 1e6b388 (owner) |
| ATA-G1 | Internally verified | ATA-CONTRACT-1.3 unchanged; 634 checks + PF034C 30 + 55 anchors; Q01 / Q03 / Q04 preserved |
| ATA-G2 | Internally verified | AUD-ATA4-01 corrected; W0-PROC-01..14; NC01–22 + XVER-00..07; adapter suite 211 / 211 (3.11, 3.13, frozen reviewers); independent audits aud1..aud4, final GO |
| ATA-G3 | Internally verified (developer PC) | owner-path dry run of the fresh QA5 kit: 9 / 9 as expected, PILOT OUTCOME green; owner offline run pending |
| ATA-G4 | Internally verified within scope | A3 real display 8 / 8; SR04 / SR02 / SR08 PASS; A2 via the inherited suite (unchanged application) |
| ATA-G5 | PENDING | external independent review |
| ATA-G6 | PENDING | owner acceptance; also needs the owner's disposition of inherited application defects W0-D12..D14 (P2) |
