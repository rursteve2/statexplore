# v1.5.1 independent closure audit — preserved evidence (closeout action 4)

Preserved byte for byte from `StatExplore_v1.5.1_Independent_Closure_Audit.zip`
(SHA-256 `f24984085be2a3941dd1347cac424e80cdbe907c5ed93178abd04678db931a3a`, 20 members, extracted with Python
`zipfile`; `SHA256SUMS.txt` of the audit verifies 19 / 19 of its listed files). Nothing in this folder was edited; the
raw test logs are kept as delivered, including the dependency-blocked outcomes (`logs/selected_pytest.txt`: 846 passed,
44 skipped, 4 failed and 1 setup error because R and PySide6 were absent; `logs/round2.err`: the original Round 2
script stops at the expected new Tukey refusal).

Also preserved: the owner directive that ratifies the audit's recommendations,
`StatExplore_v1.5.1_Owner_Ratification_and_Closeout.md`
(SHA-256 `4621fb7569375540fd7b830a0250f31ac896e6488c31ececb2ad2e0a87fa01b8`), recorded as OWN-151-06 in
[decision_register_v1.5.1.csv](../decision_register_v1.5.1.csv).

Scope, as the audit states it: of the 24 findings, 22 were independently verified within its scope and two were
partially verified (SX150-AUD-015 native R education execution, SX150-AUD-020 complete archive construction); the
evidence check covered the outer manifests and the final Q1 / Q2 manifests / XML, not every nested or private member.
The reviewer is a separate AI review project, not independent human certification, and this is not a new full native
qualification. The closeout record is `docs/v1.6.0/closeout/CLOSEOUT_RECORD_v1.5.1.md`.
