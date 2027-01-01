"""Independent controller (source pilot, or frozen QA pilot with --worker-exe). No production code or expected values
cross the worker boundary."""
from pathlib import Path
import argparse,csv,hashlib,json,math,os,sys,subprocess,zipfile,uuid,datetime,shutil,traceback
from decimal import Decimal
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'reference'))
from verify_design import verify, PIN
from compare_frozen_anchors import compare
from controller import contract, display, x14, x15, x16, x16gui, x17, x17gui, x18, x18gui, x19, x20, x21, runtime
ADAPTER_VERSION='0.14.0'  # v1.9.0 (count and survival models): ATA-CONTRACT-1.11.0 unchanged (every contract file, row, tolerance, reference, case map and scorer module byte-identical; the 57 cases, 2 refusal cases, 32 A3 routes and 55 anchors preserved; the new models are covered by kit case X190); candidate-source / frozen QA runs expect 1.9.0; runtime rule CANDIDATE_INVENTORY_1.9.0 (historical lock + the 1.8.0 additions + pscl 1.5.9, OWN-190-03); 0.13.1 archives keep 1.8.1 and CANDIDATE_INVENTORY_1.8.0 and replay with --legacy. 0.13.1: v1.8.1 (corrective release): ATA-CONTRACT-1.11.0 unchanged (every contract file, row, tolerance, reference, case map and scorer module byte-identical; the 57 cases, 2 refusal cases, 32 A3 routes and 55 anchors preserved); candidate-source / frozen QA runs expect 1.8.1; runtime rule CANDIDATE_INVENTORY_1.8.0 unchanged (worker.R and every r/packages*.lock.json byte-identical, no R package changed); 0.13.0 archives keep 1.8.0 and replay with --legacy. 0.13.0: v1.8.0 (meta-analysis): ATA-CONTRACT-1.11.0 unchanged (every contract file, row, tolerance, reference, case map and scorer module byte-identical; the 57 cases, 2 refusal cases, 32 A3 routes and 55 anchors preserved; the meta-analysis itself is covered by kit case X180); candidate-source / frozen QA runs expect 1.8.0; runtime rule CANDIDATE_INVENTORY_1.8.0 (historical lock + the 1.7.0 additions + metafor 5.2-1, metadat 1.6-0, mathjaxr 2.0-0, pbapply 1.7-5, digest 0.6.39, OWN-180-05; worker.R and every earlier r/packages*.lock.json byte-identical); 0.12.1 archives keep 1.7.1 / CANDIDATE_INVENTORY_1.7.0 and replay with --legacy. 0.12.1: v1.7.1 (corrective release): ATA-CONTRACT-1.11.0 unchanged (every contract file, row, tolerance, reference, case map and scorer module byte-identical; the 57 cases, 2 refusal cases, 32 A3 routes and 55 anchors preserved); candidate-source / frozen QA runs expect 1.7.1; runtime rule CANDIDATE_INVENTORY_1.7.0 unchanged (worker.R and every r/packages*.lock.json byte-identical, no R package changed); 0.12.0 archives keep 1.7.0 and replay with --legacy. 0.12.0: v1.7.0 (CFA / SEM, private candidate): ATA-CONTRACT-1.11.0 = 1.10.0 unchanged (every 1.3 ... 1.10.0 contract file, row, tolerance, reference, case map, check table and scorer module byte-identical; the 51 cases, 2 refusal cases, 32 A3 routes and 55 anchors preserved) + ATA-228 ... ATA-233 (controller/x21.py, A1 only, data-driven: CFA ML / MLR, ordinal WLSMV, latent mediation, multigroup invariance step, latent-interaction refusal, against the frozen independent v1.7.0 oracle references); candidate-source / frozen QA runs expect 1.7.0; runtime rule CANDIDATE_INVENTORY_1.7.0 (historical lock + the 1.6.0 additions + lavaan 0.7-4, pbivnorm 0.6.0, quadprog 1.5-8, semTools 0.5-10, OWN-170-05; worker.R and r/packages.lock.json byte-identical); 0.11.3 archives keep 1.6.3 / 1.10.0 / CANDIDATE_INVENTORY_1.6.0 and replay with --legacy. 0.11.3: v1.6.3 (corrective release): ATA-CONTRACT-1.10.0 unchanged (every contract file, row, tolerance, reference and case map byte-identical; the 51 cases, 2 refusal cases, 32 A3 routes and 55 anchors preserved); candidate-source / frozen QA runs expect 1.6.3; runtime rule CANDIDATE_INVENTORY_1.6.0 unchanged (worker.R, r/packages.lock.json and r/packages_v160_additions.lock.json byte-identical, no R package changed); 0.11.2 archives keep 1.6.2 and replay with --legacy. 0.11.2: v1.6.2 (corrective release): ATA-CONTRACT-1.10.0 unchanged (every contract file, row, tolerance, reference and case map byte-identical; the 51 cases, 2 refusal cases, 32 A3 routes and 55 anchors preserved); candidate-source / frozen QA runs expect 1.6.2; runtime rule CANDIDATE_INVENTORY_1.6.0 unchanged (worker.R, r/packages.lock.json and r/packages_v160_additions.lock.json byte-identical, no R package changed); 0.11.1 archives keep 1.6.1 and replay with --legacy. 0.11.1: v1.6.1 (corrective release, freeze): ATA-CONTRACT-1.10.0 unchanged (every contract file, row, tolerance, reference and case map byte-identical; the 51 cases, 2 refusal cases, 32 A3 routes and 55 anchors preserved); candidate-source / frozen QA runs expect 1.6.1; runtime rule CANDIDATE_INVENTORY_1.6.0 unchanged (worker.R, r/packages.lock.json and r/packages_v160_additions.lock.json byte-identical, no R package changed); 0.11.0 archives keep 1.6.0 and replay with --legacy. 0.11.0: v1.6.0 (kit workstream K): ATA-CONTRACT-1.10.0 = 1.9.0 unchanged (every 1.3 ... 1.9.0 contract file, row, tolerance and case map byte-identical; the 43 cases, 32 A3 routes and 55 anchors preserved) + ATA-220 ... ATA-224 (controller/x20.py, A1 only, data-driven: the v1.6.0 typed route families reliability / agreement / factor analysis / structured mixed incl. GLMMadaptive AGHQ / longitudinal growth vs the PF107-PF115 independent references; worker/pilot_worker_x20.py; ATA-225..227 reserved for G / I / V); candidate runtime rule CANDIDATE_INVENTORY_1.6.0 (historical lock + the 1.5.0 additions + GLMMadaptive 0.9-9, OWN-160-05; PROVISIONAL until bound at build time); candidate-source / frozen QA runs expect 1.6.0; 0.10.1 archives keep 1.5.1 and replay with --legacy. 0.10.1: v1.5.1 (corrective release, integration): ATA-CONTRACT-1.9.0 unchanged (every contract file, row, tolerance and case map byte-identical; the 43 cases, 32 A3 routes and 55 anchors preserved); candidate-source / frozen QA runs expect 1.5.1; runtime rule CANDIDATE_INVENTORY_1.5.0 unchanged (worker.R and r/packages.lock.json byte-identical, no R package changed); 0.10.0 archives keep 1.5.0 and replay with --legacy. 0.10.0: v1.5.0 (kit workstream): ATA-CONTRACT-1.9.0 = 1.8.0 unchanged (every 1.3 ... 1.8.0 contract file, row, tolerance and case map byte-identical; the 39 cases, 32 A3 routes and 55 anchors preserved) + ATA-216 ... ATA-219 (controller/x19.py, A1 only: Rubin pooling algebra V15-PF06, pooled MI routes MI-R01..R05 on the V15-PF07 fixed completions, educational R code run in a fresh Rscript V15-PF15, adaptive display precision A11; worker/pilot_worker_x19.py); candidate runtime rule CANDIDATE_INVENTORY_1.5.0 (historical lock + the alpha.6 additions + mice 3.20.0; inventory PROVISIONAL until bound at build time, controller/runtime.py); candidate-source / frozen QA runs expect 1.5.0; 0.9.0 archives keep 1.4.0 and replay with --legacy. 0.9.0: Beta.2 (BETA1-ATA-01 / -02): ATA-CONTRACT-1.8.0 unchanged (every contract file, row, tolerance and case of 1.8.0 byte-identical; the 39 cases, 32 A3 routes and 55 anchors preserved); the ATA-214 contrast-SE quadratic form follows ATA-ARITH-1 (explicit left-to-right double summation, controller/x18.py; identical to CPython 3.11 sum(), so every 0.8.0 archive keeps its recomputation bit for bit, now also on CPython >= 3.12); candidate-source / frozen QA runs expect the Beta.2 candidate, which reports 1.4.0 (__candidate__ beta.2 is recorded only in _build.json); runtime rule CANDIDATE_INVENTORY_1.4.0-alpha.7 unchanged (r/packages.lock.json byte-identical, pin 622b2490); 0.8.0 archives keep 1.4.0-beta.1 and replay with --legacy. 0.8.0: Pre-beta WS-KIT: ATA-CONTRACT-1.8.0 = 1.7.0 unchanged + ATA-214, ATA-215 (controller/x18.py: standardized class probabilities / class contrast / slopes on the stored-basis route of a clm fit against the MLE verified here (42A-03); Teaching Studio project A / derived project B drawings, input refusals and finder classification (EXT-A7-03 / -01 / -02; A3 route controller/x18gui.py: real set_project A -> B, cleared output, guarded actions, delayed completion dropped, exact B numbers)); candidate runtime rule CANDIDATE_INVENTORY_1.4.0-alpha.7 unchanged (no R package changed: the beta.1 runtime is the alpha.7 inventory, pin 622b2490); candidate-source / frozen QA runs expect 1.4.0-beta.1; 0.7.0 archives keep 1.4.0-alpha.7 and replay with --legacy. 0.7.0: Alpha.7 WS-K: ATA-CONTRACT-1.7.0 = 1.6.0 unchanged + ATA-210..213 (controller/x17.py: Studio saved plots / favourites / reopen without refit (EXT-A6-01, decision 8; A3 route controller/x17gui.py), the historical ATA-108 band withheld and edited bounds refused (EXT-A3-03), partition identities (EXT-A4-21), a fresh robust HC3 band); candidate runtime rule CANDIDATE_INVENTORY_1.4.0-alpha.7 (no new R package; the alpha.6 rule stays for 0.6.0 replays); candidate-source / frozen QA runs expect 1.4.0-alpha.7; 0.6.0 archives keep 1.4.0-alpha.6 and replay with --legacy. 0.6.0: Alpha.6 WS-F (EXT-A5-07): ATA-CONTRACT-1.6.0 = 1.5.0 unchanged + ATA-207..209 (controller/x16.py: flexplot raw routes, flexplot fitted-route refusal, strict binding) + A3 routes for ATA-2xx where the pages allow (adapter.gui_planned); candidate runtime rule (--candidate-runtime: controller/runtime.py, the pinned candidate inventory = Alpha.2 portable files + approved additions); candidate-source / frozen QA runs expect 1.4.0-alpha.6; 0.5.0 archives keep 1.4.0-alpha.5. 0.5.0: Alpha.5 WS-E: ATA-CONTRACT-1.5.0 = 1.4.3 unchanged + C/D cases ATA-201..206 (controller/x15.py, synthetic fixtures reference/x15); candidate-source / frozen QA runs expect the Alpha.5 candidate 1.4.0-alpha.5; adapter 0.4.4 / 0.4.5 archives keep their own rule (1.4.0-alpha.3). 0.4.5: AUD22-06: the R installer's uninstall log R/unins000.dat / .exe (not runtime; records the installing user and computer) may be absent from a QA build, everything else of R/ and rlib/ still byte-identical to the accepted portable. 0.4.4: Alpha.3 qualification: the application version expected of a run follows its mode (baseline alpha.2 source -> 1.4.0-alpha.2; candidate source / frozen QA -> the Alpha.3 candidate 1.4.0-alpha.3); contract unchanged (ATA-CONTRACT-1.4.3). 0.4.3: ATA-CONTRACT-1.4.3 (GLM keys of ATA-110 / -111 with the tolerance of the declared convergence criterion, ATA-X14-F04 decision). 0.4.2: ATA-CONTRACT-1.4.2 (additive: dual-leg GLM keys of ATA-110 / -111, AUD21-05); reviewer compares the per-case claimed check files (AUD21-03). 0.4.1: ATA-CONTRACT-1.4.1 (additive: C13 / C14 typed records, ATA-102 emmeans note); Windows error mode at start. 0.4.0: ATA-CONTRACT-1.4, + cases ATA-101..114, ATA-R02 (controller/x14.py). 0.3.3: W0 closure (AUD-ATA4-01)
# Informational R start-up lines observed and reviewed (afex's documented Type III coding; lme4 method registration).
# Anything else on R's stderr, or any warning of the read-only capture, makes the case REVIEW.
STDERR_ALLOW={'ATA-003':("Registered S3 method overwritten by 'lme4':",'  method           from','  na.action.merMod car','Contrasts set to contr.sum for the following variables: v002')}
SRC_PIN='b9c24312434938cf11927f6712e19405172381e62d21a92505f51c74bee94d82'
PORTABLE_PIN='b81784d2571323782aa1a32f5d1920cce49c8d08699f69dfe3e24df6b757380b'
IDS_13=[f'ATA-{i:03}' for i in range(1,9)]+['ATA-R01']   # ATA-CONTRACT-1.3 (frozen W0 cases)
IDS_14=IDS_13+x14.IDS                                     # ATA-CONTRACT-1.4 .. 1.4.3 = 1.3 + the W1 cases (adapters 0.4.x)
IDS_15=IDS_14+x15.IDS                                     # ATA-CONTRACT-1.5.0 = 1.4.3 + the C/D cases (adapter 0.5.0)
IDS_16=IDS_15+x16.IDS                                     # ATA-CONTRACT-1.6.0 = 1.5.0 + ATA-207..209 (adapter 0.6.0)
IDS_17=IDS_16+x17.IDS                                     # ATA-CONTRACT-1.7.0 = 1.6.0 + ATA-210..213 (adapter 0.7.0)
IDS_18=IDS_17+x18.IDS                                     # ATA-CONTRACT-1.8.0 = 1.7.0 + ATA-214, ATA-215 (adapter 0.8.0)
IDS=IDS_18                                                # the 39 cases of ATA-CONTRACT-1.8.0 (inherited name and pins: adapters 0.8.0 - 0.10.0)
IDS_V15=list(x19.IDS)                                     # adapter 0.10.0: the v1.5.0 cases ATA-216 ... ATA-219 (ATA-CONTRACT-1.9.0)
IDS_19=IDS_18+IDS_V15                                     # ATA-CONTRACT-1.9.0 = 1.8.0 + ATA-216 ... ATA-219
IDS_V16=list(x20.IDS)                                     # adapter 0.11.0: the v1.6.0 cases ATA-220 ... ATA-224 (ATA-CONTRACT-1.10.0)
IDS_110=IDS_19+IDS_V16                                    # ATA-CONTRACT-1.10.0 = 1.9.0 + ATA-220 ... ATA-224
IDS_V17=list(x21.IDS)                                     # adapter 0.12.0: the v1.7.0 CFA / SEM cases ATA-228 ... ATA-233 (ATA-CONTRACT-1.11.0)
IDS_111=IDS_110+IDS_V17                                   # ATA-CONTRACT-1.11.0 = 1.10.0 + ATA-228 ... ATA-233
PLANNED=IDS_111                                           # what a current (0.12.0 / 0.12.1 / 0.13.0 / 0.13.1 / 0.14.0) run plans, in this order (0.11.0 - 0.11.3 planned IDS_110)
REFUSAL={'ATA-R01':'GEE has no random effects'}  # NC12: case -> required start of the production refusal message
BASELINE_APP_VERSION='1.4.0-alpha.2'    # the accepted baseline (pinned source / portable archives)
CANDIDATE_APP_VERSION='1.9.0'           # the candidate under qualification (adapter 0.14.0, v1.9.0; the build reports the version it would be promoted as): --candidate-src and frozen QA runs
# adapter -> the candidate version its candidate-source / frozen QA runs had to report (0.4.4 introduced the rule)
CANDIDATE_RULE={'0.4.4':'1.4.0-alpha.3','0.4.5':'1.4.0-alpha.3','0.5.0':'1.4.0-alpha.5','0.6.0':'1.4.0-alpha.6','0.7.0':'1.4.0-alpha.7','0.8.0':'1.4.0-beta.1','0.9.0':'1.4.0','0.10.0':'1.5.0','0.10.1':'1.5.1','0.11.0':'1.6.0','0.11.1':'1.6.1','0.11.2':'1.6.2','0.11.3':'1.6.3','0.12.0':'1.7.0','0.12.1':'1.7.1','0.13.0':'1.8.0','0.13.1':'1.8.1',ADAPTER_VERSION:CANDIDATE_APP_VERSION}
CANDIDATE_RULE_ADAPTERS=tuple(CANDIDATE_RULE)   # adapters that expect a candidate version in candidate / frozen modes
def expected_app_version(d):
    """Application version a case of THIS run must report (adapter 0.4.4 rule, 0.5.0 table). Read from the run manifest
    next to the case folder: archives of adapters <= 0.4.3 (replayed with --legacy / --rescore) and the baseline source
    mode ran the accepted alpha.2 version string; a candidate-source or frozen QA run must report the candidate of the
    adapter that wrote it (0.4.4 / 0.4.5: the Alpha.3 candidate; 0.5.0: the Alpha.5 candidate). Identity itself is pinned
    by the worker executable SHA-256 / candidate tree digest; this is the consistency check of the reported version."""
    run=load(Path(d).parent.parent/'run_manifest.json')
    if run.get('adapter') not in CANDIDATE_RULE or run.get('mode')=='SOURCE_REAL_R_PILOT_NOT_PORTABLE':return BASELINE_APP_VERSION
    return CANDIDATE_RULE[run['adapter']]
WORKER_R_PIN='d7fe1f46f05448d93014014778a7df1d0565edabf909f50d54f77f1b494ac5f5' # statexplore/r/worker.R in the pinned source zip (v0.2.1)
OPTIONAL_RUNTIME={'r/unins000.dat','r/unins000.exe'}   # adapter 0.4.5 (AUD22-06): the R installer's uninstall log and uninstaller
LOCK_MEMBER='StatExplore/rlib/packages.lock.json' # accepted R package lock; copy in reference/ is checked against the portable at run time
ENV_KEEP=('SYSTEMROOT','WINDIR','SYSTEMDRIVE','PATH','PATHEXT','COMSPEC','TEMP','TMP','USERPROFILE','HOMEDRIVE','HOMEPATH','APPDATA',
          'LOCALAPPDATA','PROGRAMDATA','PROGRAMFILES','NUMBER_OF_PROCESSORS','PROCESSOR_ARCHITECTURE','OS','USERNAME','COMPUTERNAME')

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()
def require(b,msg):
    if not b:raise ValueError(msg)
def readcsv(p):
    with Path(p).open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def _unique(pairs):
    keys=[k for k,_ in pairs];require(len(keys)==len(set(keys)),'duplicate JSON object key');return dict(pairs)
def load(p):
    try:return json.loads(Path(p).read_text(encoding='utf-8'),object_pairs_hook=_unique,parse_constant=lambda v: (_ for _ in ()).throw(ValueError('nonstandard JSON '+v)))
    except RecursionError:raise ValueError('JSON nested too deeply: '+Path(p).name) from None   # AUD-W0D-06
def lock():return load(ROOT/'reference/Accepted_R_Package_Lock.json')
def run_rule(d):
    """The runtime rule of the run that wrote case folder `d` (adapter 0.6.0; None = an earlier adapter: historical lock)."""
    return load(Path(d).parent.parent/'run_manifest.json').get('runtime_rule')
def run_pins(d):
    """R / package pins a case is checked against: the historical lock (accepted Alpha.2 runtime, every archive before
    0.6.0) or, under the candidate runtime rule, the historical lock + the approved additions (controller/runtime.py)."""
    return runtime.pins_for(run_rule(d))
def dump(p,d):Path(p).write_text(json.dumps(d,indent=2,allow_nan=False),encoding='utf-8')
def mark_killed(f,reason):
    """A worker killed at the time limit may already have written COMPLETED: replace its status, keep what it reported."""
    f=Path(f);rec={'status':'KILLED_BY_CONTROLLER','reason':reason,'worker_reported':None}
    if f.is_file():
        raw=f.read_text(encoding='utf-8',errors='replace')
        try:rec['worker_reported']=json.loads(raw)
        except ValueError:rec['worker_reported_raw']=raw
    f.parent.mkdir(parents=True,exist_ok=True);dump(f,rec)
PROCESS_FILE='process.json'   # controller-written process outcome of each worker run (adapter >= 0.3.2)
PROCESS_LABEL={'worker':('raw/worker_status.json','worker'),'gui':('gui/gui_status.json','GUI worker')}
NOT_STARTED='not started: '   # reason prefix of a worker the controller could not start (adapter >= 0.3.3)
class ProcessEvidenceError(ValueError):
    """AUD-ATA4-01: the process evidence itself is missing or invalid (not a worker failure). Never a pass; reported as
    EVIDENCE_INVALID so that it stays distinguishable from a worker that really failed."""
def record_process(d,proc,kind,exit_code,killed,reason=None):
    """Write the controller's own record of one worker run. proc = the records this controller already wrote for the
    case: the file must still hold exactly them (a worker writes below the case folder and could otherwise pre-seed or
    edit process.json; AUD-W0D-06)."""
    f=Path(d)/PROCESS_FILE
    if f.is_file() or proc:
        try:same=load(f)==proc
        except (ValueError,OSError):same=False
        if not same:raise ProcessEvidenceError('process record file changed outside the controller')
    proc[kind]={'exit_code':exit_code,'killed':killed,'reason':reason};dump(f,proc)
def _valid_record(kind,rec):
    """Schema of one process record: a killed worker has no exit code and a non-empty reason; a worker that exited has
    an integer exit code (not a boolean) and no reason. Anything else is invalid evidence, never 'no record'."""
    label=PROCESS_LABEL[kind][1]
    if type(rec) is not dict:raise ProcessEvidenceError(f'{label} process record is not an object ({type(rec).__name__})')
    if set(rec)!={'exit_code','killed','reason'}:raise ProcessEvidenceError(f'{label} process record fields {sorted(rec)}, expected exit_code, killed, reason')
    k,x,why=rec['killed'],rec['exit_code'],rec['reason']
    if type(k) is not bool:raise ProcessEvidenceError(f'{label} process record: killed is not a boolean')
    if k and not (x is None and type(why) is str and why.strip()):raise ProcessEvidenceError(f'{label} process record: a killed worker must have exit_code null and a reason')
    if not k and x is None:   # AUD-W0D-03: the process could not be started (no exit code, the start error as reason)
        if not (type(why) is str and why.startswith(NOT_STARTED) and why[len(NOT_STARTED):].strip()):raise ProcessEvidenceError(f'{label} process record: an exited worker must have an integer exit_code and reason null (or reason "{NOT_STARTED}<error>" when it never started)')
    elif not k and not (type(x) is int and why is None):raise ProcessEvidenceError(f'{label} process record: an exited worker must have an integer exit_code and reason null')
    return rec
def _process_file(d):
    f=Path(d)/PROCESS_FILE
    if not f.is_file():raise ProcessEvidenceError('missing process record file')
    try:pr=load(f)
    except ValueError as e:raise ProcessEvidenceError(f'unreadable process record file: {e}')
    if type(pr) is not dict:raise ProcessEvidenceError('process record file is not an object')
    return pr
def process_records(d,gui_planned):
    """Current evidence (adapter >= 0.3.2): process.json must exist, be an object with only worker / gui records, hold a
    valid worker record (every planned case starts its worker) and no GUI record for a case whose GUI is not planned
    (refusal case, run without --gui). Whether a planned GUI record must exist depends on the A1 outcome (see review)."""
    pr=_process_file(d)
    if not set(pr)<={'worker','gui'}:raise ProcessEvidenceError(f'unknown process records {sorted(set(pr)-{"worker","gui"})}')
    if 'worker' not in pr:raise ProcessEvidenceError('missing worker process record')
    if 'gui' in pr and not gui_planned:raise ProcessEvidenceError('GUI process record for a case without a planned GUI run')
    for k,v in pr.items():_valid_record(k,v)
    return pr
def process_failure(d,kind,required=True):
    """W0-D11: the failure detail of a worker run, derived from the returned evidence only, so the controller's run and the
    independent replay state the same outcome. None = the process ended normally (exit 0, not killed). A killed worker
    is a failure whatever it wrote (W0-D10). required=True (current evidence): the record must be present and valid
    (AUD-ATA4-01: a null or malformed record is never 'absent'). required=False only for archives of adapter 0.3.1,
    which have no process.json: only the kill is known there."""
    status,label=PROCESS_LABEL[kind];d=Path(d)
    killed=False;st=None
    if (d/status).is_file():   # written by the worker unless the controller killed it: an unreadable file means 'not killed'
        try:st=load(d/status);killed=st.get('status')=='KILLED_BY_CONTROLLER'
        except (ValueError,AttributeError):pass
    rec=None
    if required or (d/PROCESS_FILE).is_file():
        pr=_process_file(d)
        if kind not in pr:
            if required:raise ProcessEvidenceError(f'missing {label} process record')
        else:rec=_valid_record(kind,pr[kind])
    if rec is not None:
        if rec['killed']!=killed:raise ProcessEvidenceError(f'{label} process record and status file disagree about the kill')
        if killed and st.get('reason')!=rec['reason']:raise ProcessEvidenceError(f'{label} process record and status file disagree about the kill reason')   # AUD-W0D-05
        if not killed and rec['exit_code'] is None:   # never started: it cannot have produced output (AUD-W0D-09 / -11)
            if kind=='worker':extra=sorted({q.name for q in d.iterdir()}-{'input.csv','x20_config.json','x21_config.json',PROCESS_FILE,'worker.log','review_error.txt'})   # 0.11.0: x20_config.json is a controller input, like input.csv (0.12.0: x21_config.json too)
            else:g=d/'gui';extra=['gui'] if g.exists() and (not g.is_dir() or any(g.iterdir())) else []
            if extra:raise ProcessEvidenceError(f'{label} process record says not started, but the case folder holds output ({", ".join(extra[:5])})')
            return f'{label} {rec["reason"]}'
        if not killed and rec['exit_code']!=0:return f'{label} exit {rec["exit_code"]}'
    return f'{label} timeout' if killed else None
def detail(e,d):
    """Failure detail without the absolute evidence folder (it differs between the run and every replay; AUD-W0D-04)."""
    t=str(e)
    for v in {str(Path(d).resolve()),str(Path(d))}:
        for form in (v,v.replace('\\','\\\\'),Path(v).as_posix()):t=t.replace(form,'<case>')
    return t
def failed_status(e,d,result):
    """Status of a case / GUI run whose evaluation raised: invalid process evidence, else FAIL when the worker wrote a
    result and BLOCKED when it did not."""
    return 'EVIDENCE_INVALID' if isinstance(e,ProcessEvidenceError) else ('FAIL' if (Path(d)/result).is_file() else 'BLOCKED')
def kill_tree(p):
    """Terminate a timed-out worker and its child processes (R). Never wait forever on a process that survived taskkill."""
    if os.name=='nt':subprocess.run(['taskkill','/F','/T','/PID',str(p.pid)],capture_output=True)
    else:p.kill()
    try:p.wait(timeout=60)
    except subprocess.TimeoutExpired:
        p.kill();p.wait()
def rows(r,table):
    ts=[t for t in r['tables'] if t['name']==table];require(len(ts)==1,'missing or duplicate table '+table);t=ts[0]
    require(len(t['columns'])==len(set(t['columns'])),'duplicate columns '+table)
    require(all(len(x)==len(t['columns']) for x in t['rows']),'malformed table '+table)
    return [dict(zip(t['columns'],x)) for x in t['rows']]
def cell(r,t,col,**selector):
    xs=[x for x in rows(r,t) if all(x.get(k)==v for k,v in selector.items())];require(len(xs)==1,f'nonunique selection {t} {selector}')
    require(col in xs[0],f'missing column {t}.{col}');v=xs[0][col];require(type(v) in (int,float) and math.isfinite(v),f'nonfinite/non-numeric {t}.{col}');return v

def extract(c,r):
    # semantic selection, no positional coefficient extraction.
    def one(t,col,**s):return cell(r,t,col,**s)
    if c in IDS[:3]:
        t={'ATA-001':'Welch t-test','ATA-002':'Paired-samples t-test','ATA-003':'ANOVA table'}[c];sel={'effect':'Group'} if c=='ATA-003' else {};p=one(t,'p',**sel);require(0<p<=1,'invalid p');return {'statistic':one(t,'F' if c=='ATA-003' else 't',**sel),'p_value':p,'log10_p':math.log10(p)}
    if c=='ATA-004':return {f'pearson.{i}':one('Pearson correlation',col) for i,col in enumerate(['r','p','ci_low','ci_high'],1)}
    if c=='ATA-005':return {f'binary.coef.{i}':one('Coefficients','B',term=t) for i,t in enumerate(['(Intercept)','Stress','age10'],1)}
    if c=='ATA-006':
        out={f'ri.ml.coef.{i}':one('Fixed effects','estimate',term=t) for i,t in enumerate(['(Intercept)','Time','Stress'],1)}
        out.update({'ri.ml.random.1':one('Random effects (variance components)','variance_or_cov',group='ParticipantID',term='(Intercept)'), 'ri.ml.residual':one('Random effects (variance components)','variance_or_cov',group='Residual',term='(residual)'), 'ri.ml.ll':one('Model fit','logLik')});return out
    if c=='ATA-007':return {'design.df':one('Survey design','design_df'),'mean.1':one('Weighted means','mean',variable='y'),'mean.2':one('Weighted means','se',variable='y')}
    return {} # fixed-scale PF034C is not comparable to the app default-scale configuration

def listify(v):return v if isinstance(v,list) else [v]
def verify_sample(c,cap,roster,dataset):
    ix=listify(cap['row_index']);require(all(type(x)==int for x in ix),'noninteger R row index');require(len(ix)==len(set(ix)),'duplicate R rows')
    expected={int(x['csv_data_row_1based']):json.loads(x['identity_json']) for x in roster};require(set(ix)==set(expected),'wrong analysis membership')
    require(set(cap['identities'])==set(next(iter(expected.values()))),'wrong identity columns')
    for k,values in cap['identities'].items():
        require(listify(values)==[expected[i][k] for i in ix],f'wrong raw identity {k}')
    if c in ('ATA-005','ATA-006','ATA-007','ATA-008'):
        native=cap['native'];require(native['nobs']==len(ix),'native nobs mismatch');nr=listify(native['rows']);require(len(nr)==len(ix) and set(nr)==set(map(str,ix)),'native fit/domain row IDs mismatch')
    if c=='ATA-001':require(listify(cap['group'])==[dataset[i-1]['Group'] for i in ix],'wrong factor mapping')
    if c=='ATA-005':
        require(cap['native']['family']=='binomial' and cap['native']['link']=='logit' and cap['native']['converged'] is True,'incorrect logistic family or convergence')
        require(all(abs(a-(float(dataset[i-1]['Age'])-50)/10)<=1e-14 for i,a in zip(ix,listify(cap['age10']))) and len(listify(cap['age10']))==len(ix),'wrong age10')
        require(listify(cap['event'])==[int(dataset[i-1]['Event']) for i in ix],'wrong binary event')
    if c=='ATA-008':
        nat=cap['native'];require(type(nat.get('error')) is int and nat['error']==0,'GEE did not converge')
        require(nat.get('scale_fix') is False and nat.get('corstr')=='independence','GEE effective control is not default estimated-scale independence')
    if c=='ATA-006':require('lme' in listify(cap['native']['class']) and cap['native']['method']=='ML' and listify(cap['native']['groups'])==['sx_id'],'wrong ML/random-intercept fit')
    return len(ix)

def verify_configuration(c,cfg,r):
    simple={
      'ATA-001':('t_welch',{'dependent':['Score'],'group':['Group']},{'alternative':'two.sided','conf':.95}),
      'ATA-002':('t_paired',{'first':['Post'],'second':['Pre']},{'alternative':'two.sided','conf':.95}),
      'ATA-003':('anova_oneway',{'dependent':['Score'],'factors':['Group']},{'adjust':'tukey','conf':.95}),
      'ATA-004':('cor_pair',{'x':['Stress'],'y':['Score']},{'method':'pearson','conf':.95}),
      'ATA-005':('logistic',{'dependent':['Event'],'predictors':['Stress','age10']},{'max_predictors':6,'event':1.0,'interactions':'none','conf':.95})}  # v0.2.1: production validate() adds the max_predictors guard default (6); it does not affect the fit
    if c in simple:
        kind,roles,opts=simple[c];require(cfg['kind']==r['kind']==kind and cfg['roles']==roles and cfg['options']==opts,'analysis configuration mismatch')
        require({k:[x['name'] for x in v] for k,v in r['inputs']['variables'].items()}==roles and r['inputs']['options']==opts,'native inputs mismatch')
        if c=='ATA-001':require(cfg['filters']==[{'variable':'Group','op':'in','value':['Control','Simulation']}],'Welch filter mismatch')
        else:require(not cfg['filters'],'unexpected filter')
    elif c in ('ATA-006','ATA-008'):
        s=cfg['spec'];require(cfg['kind']=='mixed' and r['kind']=='mixed_model' and r['inputs']['spec']==s,'native mixed spec mismatch')
        required={'outcome':'Outcome','id':'ParticipantID','time':'Time','time_type':'continuous','predictors':['Stress'],'terms':[['Time'],['Stress']],'cluster':None,'method':'ML','family':'gaussian','residual':'independent','random':'intercept' if c=='ATA-006' else 'none','estimator':'mixed' if c=='ATA-006' else 'gee','force_nlme':c=='ATA-006','gee_corstr':'independence'}
        require(all(s.get(k)==v for k,v in required.items()) and not cfg['filters'],'incompatible longitudinal configuration')
    elif c=='ATA-007':
        d=cfg['spec'];require(cfg['kind']==r['kind']=='survey' and r['inputs']['design']==d and r['inputs']['analysis']=='mean' and r['inputs']['variables']==['y'],'native survey configuration mismatch')
        require(all(d.get(k)==v for k,v in {'weight':'weight','psu':'psu','strata':'stratum','fpc':None,'nest':True,'lonely_psu':'fail','replicate_weights':[]}.items()) and not cfg['filters'],'survey design mismatch')

def evaluate_refusal(c,d,worker_sha=None,module_root=None,process_required=True):
    """NC12: the request must be refused by the production validation boundary with zero side effects: no R process,
    no result, no session folder, no artifacts, no capture."""
    f=process_failure(d,'worker',process_required);require(f is None,f)
    st=load(d/'raw/worker_status.json');env=load(d/'raw/environment.json');cfg=load(d/'raw/configuration.json')
    require(cfg['case']==c and cfg['dataset_sha256']==sha(d/'input.csv'),'fixture identity mismatch')
    sp=cfg.get('spec') or {}   # FABLE-R2-03: the request really is the declared unsupported one (GEE + random intercept)
    require(cfg['kind']=='mixed' and sp.get('estimator')=='gee' and sp.get('random')=='intercept' and sp.get('outcome')=='Outcome' and sp.get('id')=='ParticipantID','refusal case configuration is not the declared request')
    require(env['app_version']==expected_app_version(d),'application version mismatch')
    require((env['frozen'] is False and worker_sha is None) or (env['frozen'] is True and env['executable_sha256']==worker_sha),'worker mode/executable mismatch')
    if module_root is not None:require(env['source_module'].replace('\\','/').casefold().startswith(module_root.replace('\\','/').rstrip('/').casefold()+'/'),'application module not loaded from the pinned source / verified QA tree')
    side=sorted(p.relative_to(d/'raw').as_posix() for p in (d/'raw').rglob('*') if p.name not in ('worker_status.json','environment.json','configuration.json','refusal.json'))
    if st.get('status')!='REFUSED':
        return {'case_id':c,'status':'FAIL','detail':'unsupported request was not refused (worker status %s)'%st.get('status'),'side_effects':side[:20]}
    ref=load(d/'raw/refusal.json');ok=ref.get('refused') is True and ref.get('r_started') is False and str(ref.get('message','')).startswith(REFUSAL[c]) and not side
    return {'case_id':c,'status':'REFUSAL_PASS' if ok else 'FAIL','message':ref.get('message'),'side_effects':side}

def evaluate(c,d,case,roster,keys,refs,worker_sha=None,module_root=None,process_required=True):
    if c in x21.IDS:return x21.evaluate(c,d,case,refs,worker_sha,module_root,process_required)   # ATA-CONTRACT-1.11.0 case
    if c in x20.IDS:return x20.evaluate(c,d,case,refs,worker_sha,module_root,process_required)   # ATA-CONTRACT-1.10.0 case
    if c in x19.IDS:return x19.evaluate(c,d,case,refs,worker_sha,module_root,process_required)   # ATA-CONTRACT-1.9.0 case
    if c in x18.IDS:return x18.evaluate(c,d,case,refs,worker_sha,module_root,process_required)   # ATA-CONTRACT-1.8.0 case
    if c in x17.IDS:return x17.evaluate(c,d,case,refs,worker_sha,module_root,process_required)   # ATA-CONTRACT-1.7.0 case
    if c in x16.IDS:return x16.evaluate(c,d,case,refs,worker_sha,module_root,process_required)   # ATA-CONTRACT-1.6.0 case
    if c in x15.IDS:return x15.evaluate(c,d,case,refs,worker_sha,module_root,process_required)   # ATA-CONTRACT-1.5.0 case
    if c in x14.IDS:return x14.evaluate(c,d,case,roster,refs,worker_sha,module_root,process_required)   # ATA-CONTRACT-1.4 case
    if c in REFUSAL:return evaluate_refusal(c,d,worker_sha,module_root,process_required),[]
    f=process_failure(d,'worker',process_required);require(f is None,f)
    r=load(d/'raw/result.json'); cap=load(d/'raw/capture.json'); cfg=load(d/'raw/configuration.json'); env=load(d/'raw/environment.json'); prov=r['values']['analysis_provenance']; bound=load(d/'raw/bound.json')
    require(load(d/'raw/worker_status.json')['status']=='COMPLETED','worker incomplete');require(r['status'] in ('ok','warning'),'bad analysis status')
    verify_configuration(c,cfg,r)
    require(cfg['case']==c and cfg['dataset_sha256']==case['dataset_sha256']==sha(d/'input.csv'),'fixture identity mismatch')
    require(prov['input_sha256']==bound['input_sha256']==sha(d/'raw/session/data.csv'),'fit input CSV mismatch');require(prov['script_sha256']==sha(d/'raw/executed.R'),'script hash mismatch')
    require(prov['content_id']==bound['content_id'] and prov['view_id']==bound['view_id'],'view identity mismatch');require(r['script'].encode()==(d/'raw/executed.R').read_bytes(),'serialized script mismatch')
    require(r['engine']['engine']=='R' and r['engine']['version'].startswith('R version 4.6.2'),'unexpected R runtime');require(env['app_version']==expected_app_version(d),'application version mismatch')
    require((env['frozen'] is False and worker_sha is None) or (env['frozen'] is True and env['executable_sha256']==worker_sha),'worker mode/executable mismatch')
    require(env['worker_script_sha256']==WORKER_R_PIN,'R worker script differs from the pinned source')
    if module_root is not None:require(env['source_module'].replace('\\','/').casefold().startswith(module_root.replace('\\','/').rstrip('/').casefold()+'/'),'application module not loaded from the pinned source / verified QA tree')
    pins=run_pins(d);require(r['engine']['version']==pins['R'],'R version differs from the accepted lock')
    for pkg,ver in {**r['engine']['packages'],**load(d/'raw/capture_versions.json')['packages']}.items():require(type(ver) is str and str(pins['packages'].get(pkg)).replace('-','.')==ver.replace('-','.'),f'R package {pkg} {ver} differs from the accepted lock') # lock 3.1-5 == packageVersion 3.1.5
    n=verify_sample(c,cap,roster,readcsv(d/'input.csv'));require(r['n_used']==n,'result n mismatch')
    obs=extract(c,r); observed=[{'case_id':c,'reference_key':k,'value':repr(v)} for k,v in obs.items()];dump(d/'observations.json',observed)
    checks=compare(keys,observed)
    if c=='ATA-008':   # W0-Q04: the 30 original PF034C keys, re-applied to the native fit with their original tolerances
        from controller import pf034c
        checks=pf034c.evaluate(readcsv(d/'input.csv'),cap['native'],contract._native_names(cap,cfg,'coef_names') or [],refs['PF034C','ATA-008'])
    # W0.02 frozen contract (ATA-CONTRACT-1): every mandatory check against the frozen references, nothing computed
    # from the application output. MISSING = coverage gap (e.g. a surface an older QA build did not capture).
    recs=contract.evaluate_case(c,r,cap,cfg,refs);dump(d/'contract_checks.json',recs);cs=contract.summarize(recs)
    log=load(d/'raw/r_log.json');unexpected=[x for x in listify(log['stderr_tail']) if x not in STDERR_ALLOW.get(c,())]+listify(log['capture_warnings'])
    decisions=sorted({x['check_id'] for x in recs if x['verdict']=='DECISION_PENDING'})
    if any(x['anchor_verdict']!='PASS' for x in checks) or cs['fail']:status='FAIL'
    elif cs['missing']:status='INCOMPLETE'           # mandatory evidence absent: HOLD, never a pass
    elif r['status']!='ok' or r['messages'] or unexpected:status='REVIEW'
    elif decisions:status='REVIEW'                   # owner decision pending (e.g. W0-Q01)
    else:status='CONTRACT_PASS'
    summary={'case_id':c,'status':status,'n_used':n,'anchors':len(checks),'passed':sum(x['anchor_verdict']=='PASS' for x in checks),'messages':r['messages'],
             'unexpected_r_output':unexpected,'contract':cs,'decisions_pending':decisions}
    if c=='ATA-008':summary['supplemental_reference']='PF034C-R1 (supplemental, W0-Q04): %d/%d checks pass'%(cs['r1_pass'],cs['r1_checks'])
    return summary,checks

def evaluate_gui(c,d,refs,worker_sha=None,module_root=None,process_required=True):
    """A3: the case run through the real Qt pages (gui/ written by the --ata-gui seam). Display contract, the GUI-path
    result scored on the same stored contract, exact parity with the A1 result and Copy-tables fidelity."""
    if c in x18gui.IDS:return x18gui.evaluate_gui(c,d,refs,worker_sha,module_root,process_required)   # ATA-CONTRACT-1.8.0 A3 route (ATA-215)
    if c in x17gui.IDS:return x17gui.evaluate_gui(c,d,refs,worker_sha,module_root,process_required)   # ATA-CONTRACT-1.7.0 A3 route (ATA-210)
    if c in x15.IDS or c in x16.IDS:return x16gui.evaluate_gui(c,d,refs,worker_sha,module_root,process_required)   # ATA-CONTRACT-1.6.0 A3 route of a 2xx case
    if c in x14.IDS:return x14.evaluate_gui(c,d,refs,worker_sha,module_root,process_required)   # ATA-CONTRACT-1.4 case
    f=process_failure(d,'gui',process_required);require(f is None,f)
    g=d/'gui';require(load(g/'gui_status.json')['status']=='COMPLETED','GUI worker incomplete')
    env=load(g/'gui_environment.json');require(env['dataset_sha256']==sha(d/'input.csv'),'GUI run used another dataset');require(env['app_version']==expected_app_version(d),'application version mismatch (GUI)')
    require((env['frozen'] is False and worker_sha is None) or (env['frozen'] is True and env['executable_sha256']==worker_sha),'GUI worker mode/executable mismatch')
    if module_root is not None:require(env['source_module'].replace('\\','/').casefold().startswith(module_root.replace('\\','/').rstrip('/').casefold()+'/'),'GUI run did not load the verified application module')
    run=load(d.parent.parent/'run_manifest.json');require(env.get('gui_rscript_sha256')==run['rscript_sha256'],'GUI session used another Rscript than the controller verified');require(env.get('settings_file')=='settings.ini','GUI session did not use the isolated settings file')
    disp=load(g/'gui_display.json');gr=load(g/'gui_result.json');a1=load(d/'raw/result.json');cfg=load(d/'raw/configuration.json')
    import re;require(re.search(r'\bn used = '+re.escape(f"{a1['n_used']:,}")+r'(?![\d,])',disp.get('text','')) is not None,'displayed n used differs from the analysed n')
    recs=display.evaluate_display(c,disp,gr,refs);dump(d/'gui_checks.json',recs);ds=display.summarize(recs)
    gp=[x for x in contract.evaluate_case(c,gr,{'native':{}},cfg,refs) if x['surface']=='stored'];dump(d/'gui_path_checks.json',gp);gs=contract.summarize(gp)
    par=display.parity(a1,gr);clip=display.clipboard_fidelity((g/'gui_clipboard.tsv').read_text(encoding='utf-8'),gr)
    if ds['fail'] or gs['fail'] or not par or clip:status='FAIL'
    elif ds['missing'] or gs['missing']:status='INCOMPLETE'
    elif ds['decision_pending'] or gs['decision_pending']:status='REVIEW'
    else:status='GUI_PASS'
    return {'status':status,'platform':env['platform'],'page':disp['page'],'display':ds,'gui_path':{k:gs[k] for k in ('checks','pass','fail','missing','decision_pending')},'parity_with_A1':par,'clipboard_missing':clip[:20]}

GUI_2XX_16=x16gui.IDS   # adapter 0.6.0: ATA-2xx cases with an A3 route (--ata-gui seam, controller/x16gui.py); ATA-206 A1 only
GUI_2XX_17=tuple(x16gui.IDS)+tuple(x17gui.IDS)   # adapter 0.7.0: + ATA-210 (controller/x17gui.py); ATA-211..213 A1 only
GUI_2XX_18=GUI_2XX_17+tuple(x18gui.IDS)   # adapter 0.8.0: + ATA-215 (controller/x18gui.py); ATA-214 A1 only
GUI_2XX_19=GUI_2XX_18                   # adapter 0.10.0: unchanged (ATA-216 ... ATA-219 are A1 only)
GUI_2XX_110=GUI_2XX_19                  # adapter 0.11.0: unchanged (ATA-220 ... ATA-224 are A1 only; their GUI routes are kit case V16)
GUI_2XX_111=GUI_2XX_110                 # adapter 0.12.0: unchanged (ATA-228 ... ATA-233 are A1 only; the SEM pages are covered by the acceptance kit)
GUI_2XX=GUI_2XX_111
def gui_planned(c,adapter=None):
    """A3 (real Qt page) is planned for every case except the refusals (validation-boundary contracts) and the C/D cases
    without a page route: adapter 0.5.0 planned no A3 for ATA-201..206; adapter 0.6.0 plans it for the cases in GUI_2XX_16;
    adapter 0.7.0 for GUI_2XX_17 (+ ATA-210); adapter 0.8.0 for GUI_2XX_18 (+ ATA-215; the others stay A1 only; documented
    in the README); adapter 0.9.0 for GUI_2XX_18; adapter 0.10.0 for GUI_2XX_19 (= GUI_2XX_18: the 1.9.0 cases are A1 only); adapter 0.10.1 for GUI_2XX_19; adapter 0.11.0 for GUI_2XX_110 (= GUI_2XX_19: the 1.10.0 cases are A1 only); adapter 0.11.1 / 0.11.2 / 0.11.3 for GUI_2XX_110; adapter 0.12.0 for GUI_2XX_111 (= GUI_2XX_110: the 1.11.0 cases are A1 only); adapter 0.12.1 for GUI_2XX_111; adapter 0.13.0 for GUI_2XX_111; adapter 0.13.1 for GUI_2XX_111; adapter 0.14.0 for GUI_2XX (= GUI_2XX_111)."""
    adapter=adapter or ADAPTER_VERSION
    if c in REFUSAL or c in x14.REFUSAL:return False
    if c in x15.IDS or c in x16.IDS or c in x17.IDS or c in x18.IDS or c in x19.IDS or c in x20.IDS or c in x21.IDS:return (adapter==ADAPTER_VERSION and c in GUI_2XX) or (adapter in ('0.12.0','0.12.1','0.13.0','0.13.1') and c in GUI_2XX_111) or (adapter in ('0.11.0','0.11.1','0.11.2','0.11.3') and c in GUI_2XX_110) or (adapter in ('0.10.0','0.10.1') and c in GUI_2XX_19) or (adapter in ('0.8.0','0.9.0') and c in GUI_2XX_18) or (adapter=='0.7.0' and c in GUI_2XX_17) or (adapter=='0.6.0' and c in GUI_2XX_16)
    return True

def mode_of(a):
    return 'FROZEN_QA_PILOT_UNACCEPTED_HOST' if a.worker_exe else ('SOURCE_CANDIDATE_UNACCEPTED' if a.candidate_src else 'SOURCE_REAL_R_PILOT_NOT_PORTABLE')

def tree_digest(src,suffixes=('.py','.R')):
    # SHA-256 over (relative path, file SHA-256) of every file with these suffixes (default: .py / .R of a source tree)
    h=hashlib.sha256()
    for f in sorted((p for p in Path(src).rglob('*') if p.is_file() and p.suffix in suffixes and '__pycache__' not in p.parts),key=lambda p:p.relative_to(src).as_posix()):  # platform-independent order
        h.update(f.relative_to(src).as_posix().encode()+b'\0'+sha(f).encode()+b'\n')
    return h.hexdigest()

DIGEST_FILE='controller_digest.txt'   # written by launcher/build_kit.py into the frozen controller bundle
def controller_digest():
    """Identity of the scoring code: SHA-256 over (path, SHA-256 of LF-normalised bytes) of controller/*.py and the
    reference .py/.R/.csv/.json files. The frozen controller has only compiled modules, so the kit build computes the
    digest from the reviewed source and bundles it (FABLE-W0C-01: the 0.3.1 kit recorded the digest of nothing)."""
    if getattr(sys,'frozen',False):
        v=(ROOT/DIGEST_FILE).read_text(encoding='ascii').strip();require(len(v)==64 and all(c in '0123456789abcdef' for c in v),'bundled controller digest malformed');return v
    h=hashlib.sha256()
    for base,suffixes in (('controller',('.py',)),('reference',('.py','.R','.csv','.json'))):
        for f in sorted((q for q in (ROOT/base).rglob('*') if q.is_file() and q.suffix in suffixes and '__pycache__' not in q.parts),key=lambda q:q.relative_to(ROOT).as_posix()):
            h.update(f.relative_to(ROOT).as_posix().encode()+b'\0'+hashlib.sha256(f.read_bytes().replace(b'\r\n',b'\n')).hexdigest().encode()+b'\n')
    return h.hexdigest()

def manifest(out):
    fs=sorted(p for p in out.rglob('*') if p.is_file() and p.name!='RESULT_SHA256SUMS.txt');(out/'RESULT_SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.relative_to(out).as_posix()}\n' for p in fs),encoding='utf-8')
def verify_runtime(portable,rscript,rlib,rule=None):
    """Every bundled R / rlib file of the runtime used must equal the accepted portable's (OPTIONAL_RUNTIME may be absent,
    adapter 0.4.5); returns the number of files verified. rule=runtime.RULE_CANDIDATE (adapter 0.6.0 / 0.7.0): the pinned
    candidate inventory of that rule instead, proved against the same Alpha.2 portable (controller/runtime.py)."""
    if rule in runtime.CANDIDATE_RULES:return runtime.verify_candidate(portable,rscript,rlib,rule)
    require(rule in (None,runtime.RULE_ACCEPTED),'unknown runtime rule')
    with zipfile.ZipFile(portable) as z:
        names=[n for n in z.namelist() if n.endswith('/R/bin/x64/Rscript.exe')];require(len(names)==1,'portable R locator ambiguous');require(hashlib.sha256(z.read(names[0])).hexdigest()==sha(rscript),'Rscript differs from accepted portable')
        # Verify all bundled R/rlib payloads before using an extracted runtime.
        base=rlib.resolve().parent;require(rlib.resolve()==base/'rlib' and rscript.resolve()==base/'R/bin/x64/Rscript.exe','select exact portable R and rlib siblings')
        count=0; expected_files=set()
        for info in z.infolist():
            if info.is_dir() or not info.filename.startswith(('StatExplore/R/','StatExplore/rlib/')):continue
            relative=info.filename.removeprefix('StatExplore/');path=base/relative
            if relative.casefold() in OPTIONAL_RUNTIME and not path.exists():continue   # AUD22-06: may be omitted, never different
            expected_files.add(relative.casefold())
            require(path.is_file() and sha(path)==hashlib.sha256(z.read(info)).hexdigest(),'runtime payload mismatch '+relative);count+=1
        actual_files={p.relative_to(base).as_posix().casefold() for folder in ('R','rlib') for p in (base/folder).rglob('*') if p.is_file()}
        require(actual_files==expected_files,'unexpected or missing runtime files')
        require(z.read(LOCK_MEMBER)==(ROOT/'reference/Accepted_R_Package_Lock.json').read_bytes(),'controller R package lock differs from the accepted portable')
    return count

def run(a):
    # archive identities pinned to the explicitly accepted artifacts. No extraction of arbitrary archives.
    require(sha(a.source)==SRC_PIN,'source archive not accepted alpha.2');require(sha(a.portable)==PORTABLE_PIN,'portable archive not accepted alpha.2');verify(a.fixtures)
    require(a.rscript.is_file() and a.rlib.is_dir(),'R executable/library missing')
    require(0<a.timeout<=86400,'timeout must be 1..86400 seconds')
    require((a.worker_exe is None)==(a.worker_sha is None),'provide both worker executable and independently verified SHA-256')
    if a.worker_sha:a.worker_sha=a.worker_sha.lower()
    require((a.worker_exe is None)==(a.worker_tree is None),'frozen mode needs --worker-tree (trusted SHA-256 manifest of the QA build)')
    if a.worker_exe:
        require(sha(a.worker_exe)==a.worker_sha,'worker executable hash mismatch')
        # The whole onedir build (exe, _internal: Python, packages, worker.R) is pinned, not just the exe.
        qa=a.worker_exe.resolve().parent;listed={}
        for line in a.worker_tree.read_text(encoding='utf-8').splitlines():
            digest,name=line.split('  ',1);require(name.casefold() not in listed,'duplicate QA manifest entry');listed[name.casefold()]=(name,digest)
        require(listed.get(a.worker_exe.name.casefold(),(None,None))[1]==a.worker_sha,'QA manifest does not list the verified executable')
        present={p.relative_to(qa).as_posix().casefold():p for p in qa.rglob('*') if p.is_file() and p.relative_to(qa).parts[0].casefold() not in ('r','rlib')}
        require(set(present)==set(listed),'QA build tree has unexpected or missing files')
        for k,(name,digest) in listed.items():require(sha(present[k])==digest,'QA build file mismatch '+name)
        print('Verified QA build files:',len(listed),flush=True)
    require(a.gui or not a.gui_offscreen,'--gui-offscreen needs --gui')
    require(not (a.candidate_src and a.worker_exe),'--candidate-src is a source-mode option');require(a.candidate_src is None or (a.candidate_src/'statexplore/__init__.py').is_file(),'--candidate-src must be a src/ folder containing statexplore')
    require(a.worker_exe or not getattr(sys,'frozen',False),'the self-contained controller runs frozen QA mode only (--worker-exe/--worker-sha); source mode needs a Python environment')
    rule=runtime.RULE_CURRENT if a.candidate_runtime else runtime.RULE_ACCEPTED   # adapter 0.11.0: CANDIDATE_INVENTORY_1.6.0
    nrt=verify_runtime(a.portable,a.rscript,a.rlib,rule);print('Verified bundled R runtime/library files (%s):'%rule,nrt,flush=True)
    out=a.out.resolve()/('ATA_Pilot_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8]);out.mkdir(parents=True)
    cases=readcsv(ROOT/'reference/Pilot_Case_Map.csv')+readcsv(ROOT/'reference/Refusal_Case_Map.csv')+x14.case_map()+x15.case_map()+x16.case_map()+x17.case_map()+x18.case_map()+x19.case_map()+x20.case_map()+x21.case_map();keys=readcsv(ROOT/'reference/Pilot_Reference_Keys.csv');rosters=readcsv(ROOT/'reference/Pilot_Expected_Input_Rosters.csv')+x14.rosters();refs=contract.load_references(a.fixtures);refs.update(x14.load_references(a.fixtures));refs.update(x15.load_references())
    dump(out/'run_manifest.json',{'adapter':ADAPTER_VERSION,'contract':x21.VERSION,'contract_sha256':sha(contract.CONTRACT),'sup1_sha256':sha(contract.SUP1),**{k:sha(f) for k,f in x14.FILES.items()},**{k:sha(f) for k,f in x15.FILES.items()},**{k:sha(f) for k,f in x16.FILES.items()},**{k:sha(f) for k,f in x17.FILES.items()},**{k:sha(f) for k,f in x18.FILES.items()},**{k:sha(f) for k,f in x19.FILES.items()},**{k:sha(f) for k,f in x20.FILES.items()},**{k:sha(f) for k,f in x21.FILES.items()},
                                  'runtime_rule':rule,'runtime_inventory_sha256':runtime.rule_files(rule)[2] if rule in runtime.CANDIDATE_RULES else None,'approved_additions_sha256':runtime.rule_files(rule)[4] if rule in runtime.CANDIDATE_RULES else None,'runtime_files_verified':nrt,'baseline':'1.4.0-alpha.2','mode':mode_of(a),'controller_digest':controller_digest(),'gui':bool(a.gui),'gui_offscreen':bool(a.gui_offscreen),'candidate_src_digest':tree_digest(a.candidate_src) if a.candidate_src else None,'worker_sha256':a.worker_sha,'worker_tree_sha256':sha(a.worker_tree) if a.worker_tree else None,'source_sha256':SRC_PIN,'portable_sha256':PORTABLE_PIN,'fixture_sha256':PIN,'planned':PLANNED,'timeout_seconds':a.timeout,'rscript_sha256':sha(a.rscript),'note':('25 frozen anchors + 30 original PF034C keys + ATA-CONTRACT-1.3 mandatory checks (PF034C-R1 supplemental) + ATA-CONTRACT-1.4.3 new cases ATA-101..114, ATA-R02 + ATA-CONTRACT-1.5.0 C/D cases ATA-201..206 + ATA-CONTRACT-1.6.0 cases ATA-207..209 + ATA-CONTRACT-1.7.0 cases ATA-210..213 + ATA-CONTRACT-1.8.0 cases ATA-214, ATA-215 + ATA-CONTRACT-1.9.0 cases ATA-216 ... ATA-219 + ATA-CONTRACT-1.10.0 cases ATA-220 ... ATA-224 (A1; synthetic fixtures and the archived alpha.3 ATA-108 result; A3 for the 2xx cases in adapter.GUI_2XX); runtime rule '+rule+'; '+('A1 + A3 (real Qt pages'+(', offscreen' if a.gui_offscreen else '')+')' if a.gui else 'A1 only')+'; not A2 workflows, not A4 offline/performance')})
    summaries=[];checks=[]
    # Keep source tree outside returned evidence. Worker gets only fixture, case and runtime paths, never reference records.
    import tempfile
    with tempfile.TemporaryDirectory(prefix='ata-source-') as tmp:
        with zipfile.ZipFile(a.source) as z:z.extractall(tmp)
        roots=[a.candidate_src.resolve()] if a.candidate_src else list(Path(tmp).glob('*/src'));require(len(roots)==1,'source root ambiguous')
        if a.candidate_src:require(tree_digest(a.candidate_src)==load(out/'run_manifest.json')['candidate_src_digest'],'candidate source changed during the run')
        # Minimal environment: no host R_LIBS / R_HOME / PYTHON* settings reach the worker or Rscript.
        wenv={k:v for k,v in os.environ.items() if k.upper() in ENV_KEEP};rl=str(a.rlib.resolve())
        wenv.update(PYTHONPATH=str(roots[0]),PYTHONNOUSERSITE='1',STATEXPLORE_R_LIB=rl,R_LIBS=rl,R_LIBS_USER=rl,R_LIBS_SITE=rl)
        module_root=(a.worker_exe.resolve().parent if a.worker_exe else roots[0]).as_posix()
        mf=load(out/'run_manifest.json');mf['worker_module_root']=module_root;dump(out/'run_manifest.json',mf)
        with zipfile.ZipFile(a.fixtures) as z:
            for case in cases:
                c=case['case_id'];d=out/'cases'/c;d.mkdir(parents=True);proc={}
                data=x17.fixture_path(case['fixture']).read_bytes() if c in x17.IDS or c in x18.IDS or c in x19.IDS or c in x20.IDS or c in x21.IDS else (x15.FIXTURES/case['fixture']).read_bytes() if c in x15.IDS or c in x16.IDS else z.read('StatExplore_Permanent_Fixtures_v0.16.0/'+case['dataset_member']);(d/'input.csv').write_bytes(data)
                try:
                    require(sha(d/'input.csv')==case['dataset_sha256'],'wrong dataset')
                    seam,wf=('--ata-pilot-x21','worker/pilot_worker_x21.py') if c in x21.IDS else ('--ata-pilot-x20','worker/pilot_worker_x20.py') if c in x20.IDS else ('--ata-pilot-x19','worker/pilot_worker_x19.py') if c in x19.IDS else (None,'worker/pilot_worker.py')
                    cmd=([str(a.worker_exe.resolve()),seam or '--ata-pilot'] if a.worker_exe else [sys.executable,str(ROOT/wf)])+['--case',c,'--dataset',str(d/'input.csv'),'--out',str(d/'raw'),'--rscript',str(a.rscript.resolve()),'--rlib',str(a.rlib.resolve())]
                    if c in x20.IDS:   # the declared configuration of the data-driven case (re-checked against raw/configuration.json)
                        dump(d/'x20_config.json',case['configuration']);cmd+=['--config',str(d/'x20_config.json')]
                    if c in x21.IDS:   # adapter 0.12.0: the same rule for the 1.11.0 cases (declared configuration only, never a reference)
                        dump(d/'x21_config.json',case['configuration']);cmd+=['--config',str(d/'x21_config.json')]
                    with (d/'worker.log').open('wb') as log:
                        try:p=subprocess.Popen(cmd,env=wenv,cwd=tmp,stdout=log,stderr=subprocess.STDOUT)
                        except OSError as e:p=None;rc=None;killed=False;why=NOT_STARTED+(f'{type(e).__name__}: {e.strerror or e}')
                        if p is not None:
                            why=None
                            try:rc=p.wait(timeout=a.timeout);killed=False
                            except subprocess.TimeoutExpired:
                                kill_tree(p);rc=None;killed=True;why=f'timeout after {a.timeout} s';mark_killed(d/'raw/worker_status.json',why)
                    record_process(d,proc,'worker',rc,killed,why);f=process_failure(d,'worker')
                    if f:raise RuntimeError(f)
                    summary,cc=evaluate(c,d,case,[r for r in rosters if r['case_id']==c],[k for k in keys if k['case_id']==c],refs,a.worker_sha,module_root);checks+=cc
                    if a.gui and gui_planned(c):   # refusal is a validation-boundary contract; the GUI refuses via a modal message
                        gcmd=([str(a.worker_exe.resolve()),'--ata-gui'] if a.worker_exe else [sys.executable,str(ROOT/'worker/gui_worker.py')])+['--case',c,'--dataset',str(d/'input.csv'),'--out',str(d/'gui'),'--rscript',str(a.rscript.resolve()),'--rlib',str(a.rlib.resolve())]+(['--offscreen'] if a.gui_offscreen else [])
                        try:
                            with (d/'gui.log').open('wb') as log:
                                try:gp_=subprocess.Popen(gcmd,env=wenv,cwd=tmp,stdout=log,stderr=subprocess.STDOUT)
                                except OSError as e:gp_=None;grc=None;gkilled=False;gwhy=NOT_STARTED+(f'{type(e).__name__}: {e.strerror or e}')
                                if gp_ is not None:
                                    gwhy=None
                                    try:grc=gp_.wait(timeout=a.timeout);gkilled=False
                                    except subprocess.TimeoutExpired:
                                        kill_tree(gp_);grc=None;gkilled=True;gwhy=f'timeout after {a.timeout} s';mark_killed(d/'gui/gui_status.json',gwhy)
                            record_process(d,proc,'gui',grc,gkilled,gwhy);f=process_failure(d,'gui')
                            if f:raise RuntimeError(f)
                            summary['gui']=evaluate_gui(c,d,refs,a.worker_sha,module_root)
                        except Exception as e:
                            summary['gui']={'status':failed_status(e,d,'gui/gui_result.json'),'detail':detail(e,d)};(d/'gui_error.txt').write_text(traceback.format_exc(),encoding='utf-8')
                except Exception as e:
                    summary={'case_id':c,'status':failed_status(e,d,'raw/result.json'),'detail':detail(e,d)};(d/'review_error.txt').write_text(traceback.format_exc(),encoding='utf-8')
                summaries.append(summary);print(c,summary['status'],*(['A3',summary['gui']['status']] if 'gui' in summary else []),flush=True)
    require([s['case_id'] for s in summaries]==PLANNED,'missing case');dump(out/'summary.json',summaries);dump(out/'checks.json',checks);manifest(out)
    archive=shutil.make_archive(str(out),'zip',out);print('Returned evidence:',archive);return 2 # pilot never claims complete gate

SEM_FLAGS=0x8003   # SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX
def suppress_error_dialogs():
    """Windows: no system error box may block the controller or a worker (adapter 0.4.1). Starting a non-PE '.exe'
    otherwise raises the modal 'Unsupported 16-Bit Application' box inside CreateProcess, which blocks Popen until someone
    dismisses it (test_w0d03 hung); with SEM_FAILCRITICALERRORS it fails at once (OSError, WinError 216). Inherited by
    every worker the controller starts, so a crashing worker cannot hold a WER box open until the case time-out either.
    Returns the previous mode (None off Windows)."""
    if sys.platform!='win32':return None
    import ctypes
    from ctypes import wintypes
    k=ctypes.WinDLL('kernel32',use_last_error=True);f=k.SetErrorMode;f.argtypes=[wintypes.UINT];f.restype=wintypes.UINT
    return f(SEM_FLAGS)
def main():
    suppress_error_dialogs()   # first: before any process is started (launcher 'run' enters here too)
    p=argparse.ArgumentParser();
    for arg in ('source','portable','fixtures','rscript','rlib','out'):p.add_argument('--'+arg,type=Path,required=True)
    p.add_argument('--worker-exe',type=Path);p.add_argument('--worker-sha');p.add_argument('--worker-tree',type=Path,help='trusted SHA-256 manifest of every QA build file except R/ and rlib/');p.add_argument('--candidate-src',type=Path,help='developer only: run the worker against this UNACCEPTED source tree (src/) instead of the pinned alpha.2 source; mode SOURCE_CANDIDATE_UNACCEPTED, tree digest recorded');p.add_argument('--gui',action='store_true',help='also run every case through the real Qt pages (A3, --ata-gui seam)');p.add_argument('--gui-offscreen',action='store_true',help='developer only: Qt offscreen platform (recorded; the owner run uses the real display)');p.add_argument('--candidate-runtime',action='store_true',help='adapter 0.6.0 - 0.10.0: verify the R runtime against the pinned candidate inventory (reference/runtime, rule %s; Alpha.2 portable files + approved additions) instead of requiring the Alpha.2 portable files only'%runtime.RULE_CANDIDATE);p.add_argument('--timeout',type=int,default=600,help='per-case worker time limit in seconds (default 600)');return run(p.parse_args())
if __name__=='__main__':sys.exit(main())
