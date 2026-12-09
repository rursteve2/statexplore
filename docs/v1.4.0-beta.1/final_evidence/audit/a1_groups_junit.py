import re,os,sys,xml.etree.ElementTree as ET,collections,json
bat=open('/mnt/e/sx_pb_work/full2.bat').read()
listed=re.findall(r'tests\\(test_\w+\.py)',bat)
src='/mnt/e/sx_pb_work/final_evid/audit/src/tests'
files=sorted(f for f in os.listdir(src) if f.startswith('test') and f.endswith('.py'))
print('test files in tests/ @c311f9b:',len(files),'listed in bat:',len(listed),'unique',len(set(listed)))
print('missing from bat:',sorted(set(files)-set(listed)));print('in bat not in tree:',sorted(set(listed)-set(files)))
print('dups:',[k for k,v in collections.Counter(listed).items() if v>1])
allnodes={}
tot=collections.Counter()
for g in range(1,9):
    p=f'/mnt/e/sx_pb_work/logs/full2_g{g}.xml'
    r=ET.parse(p).getroot()
    c=collections.Counter()
    for tc in r.iter('testcase'):
        st='passed'
        for ch in tc:
            if ch.tag in('failure','error','skipped'): st=ch.tag
        c[st]+=1
        nid=tc.get('classname')+'::'+tc.get('name')
        allnodes.setdefault(nid,[]).append((g,st,[(ch.tag,(ch.get('message') or '')[:300]) for ch in tc if ch.tag in('skipped','failure','error')]))
    ts=[(s.get('tests'),s.get('failures'),s.get('errors'),s.get('skipped')) for s in r.iter('testsuite')]
    print('g',g,dict(c),'suite attrs',ts)
    tot+=c
print('TOTAL',dict(tot),sum(tot.values()))
json.dump(allnodes,open('a1_nodes.json','w'))
# files observed in junit
cls=set(n.split('::')[0] for n in allnodes)
mods=set(c.split('.')[1] if c.startswith('tests.') else c.split('.')[0] for c in cls)
print('modules with testcases:',len(mods)); print('listed files without testcases:',sorted(set(f[:-3] for f in listed)-mods))
dup=[n for n,v in allnodes.items() if len(v)>1]; print('dup nodeids',len(dup),dup[:5])
