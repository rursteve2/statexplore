# MA-034 Stop and recovery

Long job: leave-one-out of the 1,000 studies in `FX180-scale_1000.csv` (after confirmation). Count R processes that belong to the program before and after.

| # | Stop while | Expected |
|---|---|---|
| 1 | queued behind another job | job removed, never starts; the running job is not affected |
| 2 | one fit is running | state "stopped"; no partial numbers; draft unchanged |
| 3 | leave-one-out is running | stopped. The full fit stays valid; finished refits are discarded or shown as an incomplete set with their number, never as complete |
| 4 | the result is arriving | either the complete result or "stopped", never a mixture. Repeat 20 times with different delays |
| 5 | Stop pressed twice; Stop with nothing running | no error |

After each case: the interface reacts within 1 s and the job ends within the limit in rule file MA-035; the next fit (restraints RR REML) gives the reference values; an earlier result is unchanged; number of R processes as before; none left 10 s after the program is closed, also when it is closed during a job. If the R process is ended from outside: message, withheld result, next fit works without a restart of the program.
