"""Independent component probe, no R fit. Use exact Beta.1 source archive as argv[1]."""
import zipfile,tempfile,sys,json,copy,hashlib
from pathlib import Path
source=Path(sys.argv[1]); expected='1603a0d6a48efb43e5f4f62a81d8df304f632d500587511efd3c3288e0210ce8'
assert hashlib.sha256(source.read_bytes()).hexdigest()==expected, 'wrong source archive'
with tempfile.TemporaryDirectory() as t, zipfile.ZipFile(source) as z:
 root='statexplore-1.4.0-beta.1/'
 for n in z.namelist():
  if n.startswith(root+'src/') and not n.endswith('/'): z.extract(n,t)
 sys.path.insert(0,str(Path(t)/root/'src'))
 from statexplore.core.schema import AnalysisResult
 from statexplore.core.typed_result import typed_record,TypedResultError
 from statexplore.analysis.plots import _check_band
 rec=json.loads(z.read(root+'tests/fixtures/a3/r3fe9a94/3fe9a94_records.json'))['boot_paired']['result'];res=AnalysisResult.from_dict(rec);typed_record(res)
 checks=[]
 for keep in ['ci_low','ci_high']:
  b=copy.deepcopy(res);tb=next(t for t in b.tables if t.name=='Bootstrap confidence intervals');row=tb.rows[2];row[tb.columns.index('status')]='unavailable';row[tb.columns.index('ci_high' if keep=='ci_low' else 'ci_low')]=None;row[tb.columns.index('reason')]='test'
  try:typed_record(b);checks.append({'case':'unavailable retains '+keep,'status':'FAIL'})
  except TypedResultError as e:checks.append({'case':'unavailable retains '+keep,'status':'PASS' if 'has status' in str(e) else 'REVIEW','detail':str(e)})
 for threshold in (1.,1e-300,0,1e9,1e12,float('inf'),'1e10',True,-1e10):
  bad=[];done=[];_check_band({'conf':.95,'cond_max':threshold},[[1.]], [1.],lambda x:x,{'V':[[1.]],'lo':[None],'hi':[None]},bad,done);checks.append({'case':'invalid threshold '+repr(threshold),'status':'PASS' if any('stored band-withholding threshold' in x for x in bad) else 'FAIL','detail':bad})
 print(json.dumps(checks,indent=2));sys.exit(0 if all(x['status']=='PASS' for x in checks) else 1)
