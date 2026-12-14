import hashlib, zipfile, io, json, xml.etree.ElementTree as ET, re, collections, pathlib
P=pathlib.Path('/mnt/data')
def sha(b):return hashlib.sha256(b).hexdigest()
def manifest(z,n):
    base=n.rsplit('/',1)[0]+'/' if '/' in n else ''
    errors=[]; count=0
    for line in z.read(n).decode('utf-8-sig').splitlines():
        m=re.fullmatch(r'([0-9a-fA-F]{64})\s+\*?(.*)',line)
        if not m: errors.append(['invalid_line',line[:100]]);continue
        h,k=m.groups(); k=k.replace('\\','/'); count+=1
        if base+k not in z.namelist():errors.append(['missing',k])
        elif sha(z.read(base+k))!=h.lower(): errors.append(['mismatch',k])
    return {'entries':count,'errors':errors}
def xml(z):
    bad=[]; count=0
    for n in z.namelist():
        if n.lower().endswith('.xml'):
            count+=1
            try: ET.fromstring(z.read(n))
            except Exception as e:bad.append([n,str(e)])
    return {'count':count,'bad':bad}
def junit(z,names):
    counts=collections.Counter()
    for n in names:
        root=ET.fromstring(z.read(n)); ss=[root] if root.tag=='testsuite' else root.findall('testsuite')
        for s in ss:
            for k in ['tests','failures','errors','skipped']:counts[k]+=int(s.attrib.get(k,0))
    counts['passed']=counts['tests']-counts['skipped']-counts['failures']-counts['errors'];return dict(counts)
res={}
with zipfile.ZipFile(P/'statexplore-1.5.1-source.zip') as z:
    suffixes=('.py','.R','.r','.txt','.md','.json','.csv','.toml','.cfg','.ini','.spec','.iss'); rows=[]
    for n in z.namelist():
        if '/src/statexplore/' in n and not n.endswith('/') and not n.endswith(('_build.json','_build.txt','.pyc','.pyo')) and '__pycache__' not in n:
            k=n.split('/',1)[1];d=z.read(n);rows.append((k,sha(d.replace(b'\r\n',b'\n') if k.endswith(suffixes) else d)))
    res['source']={'archive_comment':z.comment.decode(),'files':len(rows),'digest':sha(''.join(f'{k}\t{h}\n' for k,h in sorted(rows)).encode())}
with zipfile.ZipFile(P/'StatExplore-1.5.1-portable.zip') as z:
    b=json.loads(z.read('StatExplore/_internal/statexplore/_build.json'));res['portable']={'build':b['commit'],'source_digest':b['src_digest'],'version':b['version'],'exe_sha256':sha(z.read('StatExplore/StatExplore.exe'))}
for fname in ['StatExplore-1.5.0-Evidence.public-2.zip','StatExplore-1.5.1-Evidence.zip']:
    with zipfile.ZipFile(P/fname) as z:
        rr={'root_manifest':manifest(z,next(n for n in z.namelist() if n.count('/')==1 and n.endswith('/SHA256SUMS.txt'))),'root_xml':xml(z),'rounds':{}}
        allj=[n for n in z.namelist() if '/suite_of_record/' in n and n.endswith('.xml')];rr['suite_of_record']=junit(z,allj) if allj else None
        for n in z.namelist():
            if '/qualification/SX_' not in n or not n.endswith('.zip'):continue
            with zipfile.ZipFile(io.BytesIO(z.read(n))) as q:
                s=json.loads(q.read('session.json'));checks=json.loads(q.read('frozen_acceptance/reviewed_checks.json'))
                row={'build':s['build'],'stage_status':dict(collections.Counter(x['status'] for x in s['stages'].values())),'manifest':manifest(q,'SHA256SUMS.txt'),'xml':xml(q),'kit':dict(collections.Counter(x['status'] for x in checks)),'kit_unique_ids':len({x['check_id'] for x in checks})}
                row['suite_junit']=junit(q,[m for m in q.namelist() if m.startswith('suite_g') and m.endswith('/junit.xml')]);rr['rounds'][s['round']]=row
        res[fname]=rr
print(json.dumps(res,indent=2))
