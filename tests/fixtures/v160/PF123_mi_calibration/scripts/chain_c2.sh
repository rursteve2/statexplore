#!/bin/bash
cd /mnt/e/sx_v160_work/mi/calib
for c in A B C D; do
  echo "START cell $c $(date)" >> logs/chain_c2.log
  cmd.exe /c 'E:\sx_v160_work\mi\calib\run.bat' c2_twolevel.R $c 1 500 main 2>&1 | grep -v singular > logs/c2_$c.log
  echo "END cell $c $(date)" >> logs/chain_c2.log
done
echo ALLDONE >> logs/chain_c2.log
