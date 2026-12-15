@echo off
set OPENBLAS_NUM_THREADS=1
set OMP_NUM_THREADS=1
"C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe" E:\sx_v160_work\mi\calib\%1 %2 %3 %4 %5
