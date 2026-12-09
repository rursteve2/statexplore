import zipfile,hashlib,os
pz=zipfile.ZipFile('/mnt/e/sx_pb_work/release/StatExplore-1.4.0-beta.1-portable.zip')
root='/mnt/e/sx_pb_work/final_evid/audit/src/src/statexplore/'
pre='StatExplore/_internal/statexplore/'
n=same=diff=0;miss=[];d=[]
for e in pz.namelist():
    if e.startswith(pre) and not e.endswith('/'):
        rel=e[len(pre):]; n+=1
        p=root+rel
        if not os.path.exists(p): miss.append(rel); continue
        a=pz.read(e).replace(b'\r\n',b'\n'); b=open(p,'rb').read().replace(b'\r\n',b'\n')
        if a==b: same+=1
        else: diff+=1; d.append(rel)
print('bundled statexplore data files',n,'identical',same,'differ',diff,d[:10],'not in src',miss[:20])
top=sorted(set(e.split('/')[1] for e in pz.namelist() if e.count('/')>=1)); print('top-level',top)
