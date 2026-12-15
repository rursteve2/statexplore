#!/bin/bash
cd /mnt/e/sx_v160_work/mi/calib
go() { echo "START $* $(date)" >> logs/chain_s2.log
  cmd.exe /c 'E:\sx_v160_work\mi\calib\run.bat' "$@" main 2>&1 | grep -v singular > logs/${1%%.R}_$2.log
  echo "END $* $(date)" >> logs/chain_s2.log; }
go c3_alpha_icc.R A1 1 1000; go c3_alpha_icc.R A2 1 1000; go c3_alpha_icc.R I1 1 1000; go c3_alpha_icc.R I2 1 1000
go c4_efa.R F 1 400; go c1_pmm.R TAIL 1 500; go c1_pmm.R MCAR 1 500
echo ALLDONE >> logs/chain_s2.log
