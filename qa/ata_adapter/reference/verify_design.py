"""Check frozen pilot links, not application behavior. Standard library only."""
import csv,hashlib,io,json,sys,zipfile
from pathlib import Path
D=Path(__file__).resolve().parent
PIN='959c42ccf0aa6f5a837a18189d80f79391d6a2a86873e6d073dfdd9659db60f7'
ROOT='StatExplore_Permanent_Fixtures_v0.16.0/'
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(p):
    with p.open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))
def require(ok,msg):
    if not ok:raise ValueError(msg)
def verify(path):
    require(sha(path.read_bytes())==PIN,'fixture archive identity mismatch')
    cases=read(D/'Pilot_Case_Map.csv'); keys=read(D/'Pilot_Reference_Keys.csv'); ids={c['case_id'] for c in cases}
    require(len(ids)==len(cases)==8,'case inventory')
    require({k['case_id'] for k in keys}==ids,'key inventory')
    require(len({(k['case_id'],k['reference_identity_json']) for k in keys})==len(keys),'duplicate keys')
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None,'archive CRC')
        for c in cases:
            require(c['status']=='DESIGN_ONLY_PENDING_V136','incorrect design status')
            for role in ('dataset','reference'):
                require(sha(z.read(ROOT+c[role+'_member']))==c[role+'_sha256'],c['case_id']+' '+role+' hash')
            ref=list(csv.DictReader(io.StringIO(z.read(ROOT+c['reference_member']).decode())))
            group=[k for k in keys if k['case_id']==c['case_id']]
            require(len(group)==int(c['anchor_key_count']),c['case_id']+' count')
            for k in group:
                require(k['reference_member']==c['reference_member'],'reference path')
                ident=json.loads(k['reference_identity_json']); found=[r for r in ref if all(r.get(a)==b for a,b in ident.items())]
                require(len(found)==1,'missing or duplicate reference key')
                r=found[0]
                if c['reference_kind']=='dynamic_native':
                    require(not any(k[a] for a in ('expected','atol','rtol')),'dynamic value incorrectly frozen')
                    require(k['comparison_policy']=='dynamic native-contract check; '+r['kind'],'dynamic policy')
                else:
                    expected=(r.get('value',r.get('expected')),r.get('abs_tol',r.get('atol')),r.get('rel_tol',r.get('rtol')))
                    require(expected==tuple(k[a] for a in ('expected','atol','rtol')),'changed reference value/tolerance')
                    require(k['comparison_policy']==r.get('comparison','use archived contract'),'changed reference policy')
    print('PASS: fixture identity and CRC; '+str(len(cases))+' unique pilot cases; '+str(len(keys))+' selected archived keys; all dataset/reference hashes and frozen values/tolerances match. Dynamic keys remain unfrozen.')
    print('DESIGN ONLY: no R, StatExplore, Windows or workflow execution performed.')
if __name__=='__main__':verify(Path(sys.argv[1]))
