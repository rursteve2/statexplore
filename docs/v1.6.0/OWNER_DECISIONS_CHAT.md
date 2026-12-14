# Owner decisions given in chat, 2026-12-14 (v1.6.0 kickoff)

| ID | Decision |
|---|---|
| OWN-160-01 | **Publication:** when every mandatory gate (G0–G6) is green, publish v1.6.0 as a normal GitHub release marked **Latest**. This explicitly supersedes the handoff's PRIVATE/HOLD instruction (00_READ_FIRST, 11 §Review return, 13 §5). Same exact qualified bytes; no rebuild/repack. |
| OWN-160-02 | **Offline qualification (G4):** temporary Windows Firewall outbound-block rules for ONLY the portable StatExplore.exe and its bundled R.exe / Rscript.exe / Rterm.exe (and any other bundled child executables), with a positive network control and effective-firewall-state record; one admin prompt; rules removed afterwards. |
| OWN-160-03 | **Matched performance (G4):** when the frozen candidate is ready, message the owner; the owner closes heavy apps and leaves the PC idle. Never run unattended. |
| OWN-160-04 | **Parallelism:** 2–3 concurrent agents until the shared infrastructure (workstream A) is merged; then 4–5 concurrent agents for the method workstreams (owner follow-up, 2026-12-14). |
