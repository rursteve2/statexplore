"""step.py <app folder> <op> <project> [out project]: runs inside the code of that StatExplore.exe (no source tree)."""
import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'platform180'))
import probe
app,op,src=Path(sys.argv[1]),sys.argv[2],sys.argv[3]; probe.install(app)
import statexplore
from statexplore.core.project import Project
from statexplore.analysis.meta.model import Synthesis
from statexplore.analysis.meta.state import MetaSlot
from statexplore.analysis.sem.binding import data_identity
H=lambda o:hashlib.sha256(json.dumps(o,sort_keys=True,default=str).encode()).hexdigest()[:16]
def look(p):
    m=p.meta; pay=m.to_payload()['syntheses']
    o=(p.dataset.source.options or {}).get('cell_decimals')
    return {'version':statexplore.__version__,'format':p.loaded_version,'data':H(p.dataset.raw.astype(str).to_dict()),'cell_decimals':{k:v['d'] for k,v in (o or {}).items()},'cell_decimals_hash':H(o),
     'readable':[s.name for s in m.slots],'unreadable':[[u.name,u.reason] for u in m.unreadable],
     'definitions':{d['name']:H(d['synthesis']) for d in pay},
     'new_fields':{d['name']:{k:d['synthesis'].get(k) for k in('ci_decimals','ci_decimals_confirmed','local_arms') if d['synthesis'].get(k)} for d in pay},
     'status':{s.name:[s.status(p.dataset).state,list(s.status(p.dataset).reasons)] for s in m.slots}}
if op=='make':
    from statexplore.core.importers import import_csv,CsvOptions
    from statexplore.analysis.meta.model import LocalArm
    ds=import_csv(src,CsvOptions()); p=Project.new(ds) if hasattr(Project,'new') else Project(ds)
    cols=dict(study='study',yi='est',ci_low='low',ci_high='high',arm_t='armt',arm_c='armc')
    base=dict(kind='generic',measure='GEN',uncertainty='ci',columns=cols,direction_confirmed=True,ci_normal_confirmed=True)
    for name,kw in {'plain':{},'stated decimals':{'ci_decimals':2},'decimals confirmed':{'ci_decimals_confirmed':True},
                    'local arm':{'local_arms':(LocalArm('usual care','label only in each trial',('A','B')),)}}.items():
        s=MetaSlot(Synthesis(**base,**kw),name); d=data_identity(ds)
        from statexplore.analysis.meta.model import ENGINE_PIN
        s.fitted={'result_id':'r1','model_hash':s.synthesis.model_hash(),'engine_pin':ENGINE_PIN,'data_identity':dict(d)}
        p.meta.add(s)
    p.save(sys.argv[4]); print(json.dumps(look(p)))
else:
    b=hashlib.sha256(Path(src).read_bytes()).hexdigest(); p=Project.open(src); r=look(p)
    r['file unchanged by opening']=hashlib.sha256(Path(src).read_bytes()).hexdigest()==b
    if op=='resave':
        for s in p.meta.slots: s.name+=' (edited)'
        p.save(sys.argv[4])
    print(json.dumps(r))
