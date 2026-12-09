import sys,os
sys.path.insert(0,'/mnt/e/sx_pb_work/final_evid/audit/src/tools')
import sx_provenance as P
root='/mnt/e/sx_pb_work/final_evid/audit/src'
files=[]
for r,d,fs in os.walk(os.path.join(root,'src/statexplore')):
    for f in fs:
        p=os.path.join(r,f); files.append((os.path.relpath(p,root).replace(os.sep,'/'),open(p,'rb').read()))
print(P.tree_digest(files))
