"""Focused repeats of the four Q1 attempt-1 crash points + cancellation/recovery tests, contained job, commit guard.
As run on 31 December 2026, except that the interpreter path now comes from SX_PYTHON.  crash_point_repeats.py <rounds> <minutes>"""
import sys,os,json,time,ctypes,csv
sys.path.insert(0,r'E:\q10'); import f170_proc as P
W=os.environ['SX_WORK']; TREE=os.environ['SX_TREE']; TMP=os.environ['SX_TMP']; PY=os.environ['SX_PYTHON']   # work folder, source under test, short temp folder
class M(ctypes.Structure): _fields_=[("l",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in "tp ap tpf apf tv av ae".split()]
def free():
    m=M(); m.l=ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.apf/2**30
T={'integ2_J_V_agree_kappa':['tests/test_v160_integ2_studio.py','-k','test_J_V_studio_lists and agree_kappa'],
 'g4_csv_status':['tests/test_v132_gui.py','-k','test_ui42_49_57_csv_status_reload'],
 'g8_audit_button':['tests/test_v134_gui.py','-k','test_audit_button_writes_files'],
 'migui_M11':['tests/test_v150_migui_sens.py','-k','test_M11_complete_case_alternative'],
 'cancel_meta':['tests/test_v180_meta_gui.py','-k','test_stop_a_real_calculation_then_the_next_fit_works or test_MA034_stop'],
 'cancel_discovery':['tests/test_discovery.py','-k','test_cancel_marks_incomplete'],
 'cancel_power':['tests/test_v160_power_engine.py','-k','test_P06_cancel_partial'],
 'cancel_resume':['tests/test_v133.py','-k','test_51_cancel_kills']}
env=dict(os.environ,QT_QPA_PLATFORM='offscreen',TEMP=TMP,TMP=TMP,OPENBLAS_NUM_THREADS='1',PYTHONIOENCODING='utf-8',PYTHONPATH=TREE+r'\src',PYTHONFAULTHANDLER='1')
deadline=time.time()+float(sys.argv[2])*60; f=open(W+r'\repeats.csv','w',newline=''); w=csv.writer(f)
w.writerow('round test exit seconds peak_job_commit_GB free_commit_before_GB lowest_free_commit_GB stopped summary'.split())
for i in range(1,int(sys.argv[1])+1):
    for n,a in T.items():
        if time.time()>deadline: print('time limit'); sys.exit()
        b=free(); low=[b]
        if b<5: w.writerow([i,n,'NOT RUN','','',round(b,2),'','less than 5 GB free','']);f.flush();continue
        def stop():
            low[0]=min(low[0],free()); return 'less than 3 GB commit free' if low[0]<3 else None
        log=rf'{W}\r{i}_{n}.log'; t=time.time()
        try: r=P.run_tree([PY,'-B','-m','pytest','-q','-p','no:cacheprovider','-rfEs',rf'--basetemp={TMP}\mem_{n}',*a],log,TREE,env,300,stop=stop); why=''
        except P.StageInterrupted as e: r=e.process or {}; why=str(e)
        txt=open(log,encoding='utf-8',errors='replace').read().strip().splitlines()
        w.writerow([i,n,r.get('exit'),round(time.time()-t,1),round((r.get('observed_peak_job_commit_bytes') or 0)/2**30,2),round(b,2),round(low[0],2),why,txt[-1][:160] if txt else '']);f.flush()
print('done')
