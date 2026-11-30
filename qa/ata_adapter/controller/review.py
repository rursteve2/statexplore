"""Recompute from returned raw artifacts; never execute returned scripts."""
from pathlib import Path,PurePosixPath
import argparse,sys,zipfile,tempfile,json,hashlib,stat,io,csv
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from controller.adapter import ROOT,IDS,REFUSAL,PIN,SRC_PIN,PORTABLE_PIN,ADAPTER_VERSION,sha,require,load,readcsv,evaluate,verify,dump
from controller import contract

RESERVED={'con','prn','aux','nul',*(f'com{i}' for i in range(1,10)),*(f'lpt{i}' for i in range(1,10))}
MAX_TOTAL=256_000_000;MAX_ENTRIES=5000
def audit(archive,fixtures,worker_sha=None,worker_tree_sha=None,rescore=False):
    """Replay a returned archive. rescore=True: an archive written by an earlier adapter (0.2.1) is integrity-checked the
    same way and its raw evidence scored under the CURRENT contract; its claimed summary (older rules) is reported, not
    required to match."""
    if worker_sha:worker_sha=worker_sha.lower()
    if worker_tree_sha:worker_tree_sha=worker_tree_sha.lower()
    require((worker_sha is None)==(worker_tree_sha is None),'frozen review needs both --worker-sha and --worker-tree-sha')
    verify(fixtures)
    with tempfile.TemporaryDirectory() as td,zipfile.ZipFile(archive) as z,zipfile.ZipFile(fixtures) as pf:
        p=Path(td); infos=z.infolist();seen=set();names=[];total=0;require(len(infos)<=MAX_ENTRIES,'archive entry limit')
        for i in infos:
            n=i.filename;path=PurePosixPath(n);mode=(i.external_attr>>16)&0o170000
            require(n and '\\' not in n and ':' not in n and not path.is_absolute() and all(x not in ('.','..','') for x in n.rstrip('/').split('/')) and all(x==x.rstrip(' .') for x in n.rstrip('/').split('/')) and mode!=stat.S_IFLNK and not any(ord(ch)<32 for ch in n) and all(x.split('.')[0].casefold() not in RESERVED for x in n.rstrip('/').split('/')),'unsafe archive path')
            require(n.rstrip('/').casefold() not in seen,'archive path collision');seen.add(n.rstrip('/').casefold());total+=i.file_size;require(total<=MAX_TOTAL,'archive size limit')
            if not i.is_dir():names.append(n)
        require('RESULT_SHA256SUMS.txt' in names,'missing manifest');m=z.read('RESULT_SHA256SUMS.txt').decode();listed={}
        for line in m.splitlines():
            digest,n=line.split('  ',1);require(n not in listed,'duplicate manifest entry');listed[n]=digest
        require(set(listed)==set(names)-{'RESULT_SHA256SUMS.txt'},'manifest inventory mismatch')
        for n,h in listed.items():require(hashlib.sha256(z.read(n)).hexdigest()==h,'tampered artifact '+n)
        z.extractall(p)
        run=load(p/'run_manifest.json');require(run.get('adapter')==ADAPTER_VERSION and run.get('contract')==contract.VERSION and run.get('contract_sha256')==sha(contract.CONTRACT) and run.get('sup1_sha256')==sha(contract.SUP1) if not rescore else run.get('adapter') in ('0.2.1','0.3.0',ADAPTER_VERSION),'archive written by another adapter / contract version (use --rescore for a 0.2.1 archive)');refs=contract.load_references(fixtures);planned=run['planned'];require((planned==IDS or (rescore and planned==IDS[:8])) and run['source_sha256']==SRC_PIN and run['portable_sha256']==PORTABLE_PIN and run['fixture_sha256']==PIN,'run contract mismatch');require(run['mode']==('FROZEN_QA_PILOT_UNACCEPTED_HOST' if worker_sha else ('SOURCE_CANDIDATE_UNACCEPTED' if run.get('candidate_src_digest') else 'SOURCE_REAL_R_PILOT_NOT_PORTABLE')) and run.get('worker_sha256')==worker_sha and run.get('worker_tree_sha256')==worker_tree_sha,'run mode/worker mismatch')
        claimed=load(p/'summary.json');require([x['case_id'] for x in claimed]==planned,'case summary inventory mismatch')
        cases=[x for x in readcsv(ROOT/'reference/Pilot_Case_Map.csv')+readcsv(ROOT/'reference/Refusal_Case_Map.csv') if x['case_id'] in planned];  # a 0.2.1 archive planned the 8 pilot cases only
        keys=readcsv(ROOT/'reference/Pilot_Reference_Keys.csv');rosters=readcsv(ROOT/'reference/Pilot_Expected_Input_Rosters.csv');results=[];allchecks=[]
        require(set(x.name for x in (p/'cases').iterdir())==set(planned),'raw case inventory mismatch')
        for case in cases:
            c=case['case_id'];d=p/'cases'/c;require(sha(d/'input.csv')==case['dataset_sha256']==hashlib.sha256(pf.read('StatExplore_Permanent_Fixtures_v0.16.0/'+case['dataset_member'])).hexdigest(),'fixture mismatch '+c)
            prior=next(x for x in claimed if x['case_id']==c)
            try:
                for envf in (d/'raw').glob('environment.json'):require(load(envf)['rscript_sha256']==run['rscript_sha256'],'worker used a different Rscript than the controller verified')
                actual,cc=evaluate(c,d,case,[r for r in rosters if r['case_id']==c],[k for k in keys if k['case_id']==c],refs,worker_sha,run['worker_module_root']);allchecks+=cc
                if run.get('gui') and c not in REFUSAL:
                    from controller.adapter import evaluate_gui
                    try:actual['gui']=evaluate_gui(c,d,refs,worker_sha,run['worker_module_root'])
                    except Exception as e:actual['gui']={'status':'FAIL' if (d/'gui/gui_result.json').is_file() else 'BLOCKED','detail':str(e)}
                if not rescore:require(actual==prior,'summary inconsistent with recomputed result '+c)
            except Exception as e:
                actual={'case_id':c,'status':'FAIL' if (d/'raw/result.json').is_file() else 'BLOCKED','detail':str(e)}
                if prior.get('status') not in ('FAIL','BLOCKED'):actual['detail']='claimed result not verified: '+str(e)
            if rescore:actual['claimed_by_archive']={k:prior.get(k) for k in ('status','anchors','passed')}
            results.append(actual)
        require(load(p/'checks.json')==allchecks,'claimed anchor checks inconsistent with raw evidence') if not rescore else None
        consistent=all(a==b for a,b in zip(results,claimed)) if not rescore else None
        return {'mode':('RESCORE of adapter %s archive under %s'%(run.get('adapter'),contract.VERSION)) if rescore else 'REPLAY','archive_contract':run.get('contract'),'archive_contract_sha256':run.get('contract_sha256'),'current_contract_sha256':sha(contract.CONTRACT),'adapter':ADAPTER_VERSION,'contract':contract.VERSION,'scope':'review of source or QA pilot only; full adapter gates still pending','consistent_with_claimed_summary':consistent,'cases':results,'anchor_checks':len(allchecks),'anchor_passes':sum(x['anchor_verdict']=='PASS' for x in allchecks)}
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('archive',type=Path);a.add_argument('fixtures',type=Path);a.add_argument('--worker-sha');a.add_argument('--worker-tree-sha');a.add_argument('--rescore',action='store_true');args=a.parse_args();print(json.dumps(audit(args.archive,args.fixtures,args.worker_sha,args.worker_tree_sha,args.rescore),indent=2));sys.exit(2)
