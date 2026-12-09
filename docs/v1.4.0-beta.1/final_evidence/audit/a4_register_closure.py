"""Register closure: every cited test at c311f9b exists and passed in the full2 JUnit. python3 -I a4_register_closure.py"""
import csv,re,os,ast,glob,fnmatch,json,collections,xml.etree.ElementTree as ET
SRC='/mnt/e/sx_pb_work/final_evid/audit/src'
D=SRC+'/docs/v1.4.0-beta.1/'
# JUnit status by (module, func)
junit=collections.defaultdict(list)
for g in range(1,9):
    for tc in ET.parse(f'/mnt/e/sx_pb_work/logs/full2_g{g}.xml').getroot().iter('testcase'):
        st='passed'
        for ch in tc:
            if ch.tag in('failure','error','skipped'): st=ch.tag
        cls=tc.get('classname'); mod=cls.split('.')[1] if cls.startswith('tests.') else cls
        junit[(mod,tc.get('name').split('[')[0])].append(st)
# test defs by file via AST
defs={}
def tests_in(path):
    if path in defs: return defs[path]
    names=set()
    try: t=ast.parse(open(path,encoding='utf-8').read())
    except Exception as e: defs[path]=None; return None
    for n in ast.walk(t):
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test'): names.add(n.name)
    defs[path]=names; return names
FILE_RE=re.compile(r'((?:tests|qa/ata_adapter/tests)/[\w*]+\.py)')
def parse(cell):
    """-> list of (fileglob, namepattern or None) ; plus 'vague' flag"""
    refs=[]
    if not cell.strip(): return refs,'EMPTY'
    if not FILE_RE.search(cell): return refs,'NO_TEST_REF'
    cell=re.sub(r'(?<![/\w])(test_\w+\.py)',lambda m: (os.path.dirname(FILE_RE.findall(cell)[0])+'/'+m.group(1)),cell)
    for seg in re.split(r';|,\s*(?=(?:tests|qa)/)',cell):
        m=FILE_RE.search(seg)
        if not m: refs.append((None,seg.strip())); continue
        f=m.group(1); rest=seg[m.end():]
        rest=re.sub(r'\([^)]*\b(?:passes|exploit|timed)[^)]*\)','',rest)
        toks=re.findall(r'[A-Za-z_][\w*]*',rest)
        names=[t for t in toks if t.startswith(('test_','_','Test'))]
        if not names: refs.append((f,None))
        for n in names: refs.append((f,n))
    return refs,None
def resolve(f,n):
    files=sorted(glob.glob(os.path.join(SRC,f)))
    if not files: return 'FILE_MISSING',[]
    hits=[]
    for p in files:
        names=tests_in(p) or set()
        if n is None: hits+= [(p,x) for x in names]; continue
        pat=n if n.startswith('test') or n.startswith('Test') else '*'+n
        if '*' not in pat: m=[x for x in names if x==pat]
        else: m=[x for x in names if fnmatch.fnmatchcase(x,pat)]
        hits+=[(p,x) for x in m]
    if not hits: return 'NAME_MISSING',[]
    if f.startswith('qa/'): return 'ADAPTER_SUITE_NOT_IN_FULL2',hits
    sts=[]
    for p,x in hits:
        mod=os.path.basename(p)[:-3]; s=junit.get((mod,x))
        sts.append('NOT_IN_JUNIT' if not s else ('passed' if all(v=='passed' for v in s) else '/'.join(sorted(set(s)))))
    worst=[s for s in sts if s!='passed']
    return (worst[0] if worst else 'PASSED'),hits
out=[]
def run(reg,idcol,cols):
    rows=list(csv.DictReader(open(D+reg,encoding='utf-8-sig')))
    for r in rows:
        for c in cols:
            refs,flag=parse(r[c])
            if flag:
                out.append([reg,r[idcol],r.get('status',''),c,flag,'',r[c][:160],0]); continue
            for f,n in refs:
                if f is None:
                    out.append([reg,r[idcol],r.get('status',''),c,'FREE_TEXT','',n[:160],0]); continue
                st,h=resolve(f,n)
                out.append([reg,r[idcol],r.get('status',''),c,st,f,n or '(whole file)',len(h)])
run('defect_register_v1.4.0-beta.1.csv','id',['regression_tests'])
run('requirements_traceability_v1.4.0-beta.1.csv','id',['positive_tests','negative_tests'])
run('capability_register_v1.4.0-beta.1.csv','id',['tests'])
with open('a4_register_closure.csv','w',newline='') as fh:
    w=csv.writer(fh); w.writerow(['register','id','status','column','result','file','name_pattern','matched_defs']); w.writerows(out)
c=collections.Counter((o[0][:12],o[4]) for o in out); 
for k,v in sorted(c.items()): print(k,v)
print('\nNon-PASSED refs:')
for o in out:
    if o[4] not in('PASSED',): print(' | '.join(map(str,o)))
