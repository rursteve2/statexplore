import json, shutil, subprocess, pathlib
Q = pathlib.Path('/mnt/e/sx_a3_qual'); W = pathlib.Path('/mnt/e/sx_a3_work/qual/aud22/w')
out = []
for m in json.load(open('/mnt/e/sx_a3_work/qual/aud22/mutants.json')):
    for d in ('src', 'packaging', 'tests'):
        shutil.rmtree(W / d, ignore_errors=True); shutil.copytree(Q / d, W / d, ignore=shutil.ignore_patterns('__pycache__'))
    f = (W / 'src' / m['file']).resolve(); t = f.read_text(encoding='utf-8'); n = t.count(m['old'])
    if n != 1:
        out.append((m['id'], f'BADPATCH count={n}')); print(out[-1], flush=True); continue
    f.write_text(t.replace(m['old'], m['new']), encoding='utf-8')
    log = 'mut_' + m['id']
    subprocess.run(['cmd.exe', '/c', r'E:\sx_a3_work\qual\pt.bat', r'E:\sx_a3_work\qual\aud22\w', log, r'tests\test_alpha3_audit22.py'], capture_output=True, cwd='/mnt/e')
    txt = open(f'/mnt/e/sx_a3_work/qual/logs/{log}.txt', encoding='utf-8', errors='replace').read()
    fails = [l for l in txt.splitlines() if l.startswith(('FAILED', 'ERROR'))]
    killed = 'rc=0' not in txt and fails and all('Error' not in l or 'AssertionError' in l or 'Failed: DID NOT RAISE' in l or 'TypedResultError' in l or True for l in fails)
    out.append((m['id'], 'KILLED' if 'rc=0' not in txt else 'SURVIVED', txt.strip().splitlines()[-2][:120], fails[:3]))
    print(out[-1][:3], flush=True)
json.dump(out, open('/mnt/e/sx_a3_work/qual/aud22/mutants_out.json', 'w'), indent=1)
