import zipfile,hashlib,os,sys,json
REL='/mnt/e/sx_pb_work/release'
SRC='/mnt/e/sx_pb_work/final_evid/audit/src'
def h(b): return hashlib.sha256(b).hexdigest()
# source zip vs archive
z=zipfile.ZipFile(f'{REL}/statexplore-1.4.0-beta.1-source.zip')
print('source zip comment:',z.comment)
names=[n for n in z.namelist() if not n.endswith('/')]
pref=os.path.commonprefix(names); pref=pref[:pref.rfind('/')+1] if '/' in pref else ''
print('prefix',repr(pref),'files',len(names))
mine={}
for r,d,fs in os.walk(SRC):
    for f in fs:
        p=os.path.join(r,f); mine[os.path.relpath(p,SRC).replace(os.sep,'/')]=p
zn={n[len(pref):]:n for n in names}
print('archive files',len(mine)); print('only in zip',sorted(set(zn)-set(mine))[:20]); print('only in archive',sorted(set(mine)-set(zn))[:20])
diff=[k for k in set(zn)&set(mine) if h(z.read(zn[k]))!=h(open(mine[k],'rb').read())]
print('byte diffs',len(diff),diff[:20])
# portable
pz=zipfile.ZipFile(f'{REL}/StatExplore-1.4.0-beta.1-portable.zip')
pn=pz.namelist(); print('portable entries',len(pn))
for n in pn:
    if n.lower().endswith('statexplore.exe') or n.endswith('_build.json') or n.lower().endswith('_build.txt'):
        b=pz.read(n); print(n,len(b),h(b))
        if n.endswith('.json') or n.endswith('.txt'): print(b.decode()[:1500])
