"""Freeze the source test roster of a pinned v1.6.0 candidate (runner 1.0.0-F160.0; handoff 11 §Regression: "freeze source
test inventory before runs: collect exact node IDs, tests skipped due to runtime conditions with predeclared justification").

    python roster_freeze.py <extracted clean source root> <declared skips JSON> <out roster JSON> [--python <exe>]
                            [--env-bat <private ATA env.bat>] [--work <scratch>]

1. The stage file lists are REGENERATED from the pinned tree (tests/test_*.py of THIS extract, f160_rules.suite_groups;
   lessons "Regenerate the full-suite file list for every pinned run"); qa/ata_adapter/tests is its own stage.
2. Every stage is collected (`pytest --collect-only -q`) in a fresh process with the suite-of-record environment, so the
   roster holds the EXACT node ids (parametrized ids included).
3. The predeclared skip roster (f160_rules.load_declared) is validated against the collected ids: an exact declaration must
   name a collected node, a pattern must match at least one collected node; its category / justification are required.
4. Output: {"runner", "source_root", "tree_sha256" (path + SHA-256 of every tests/*.py and src/**/*.py file), "stages":
   {stage: {"files": [...], "nodes": [...], "count": n}}, "total", "declared_skips_sha256", "collect_errors": []}.
   A collection error, an empty mandatory stage, or an invalid declaration refuses (exit 1). Nothing is run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import f160_rules as R  # noqa: E402

KEEP_ENV = ('SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PATH', 'PATHEXT', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA', 'PROGRAMDATA',
            'NUMBER_OF_PROCESSORS', 'PROCESSOR_ARCHITECTURE', 'HOMEDRIVE', 'HOMEPATH', 'COMPUTERNAME_NOT_KEPT')


def tree_digest(src: Path) -> str:
    h = hashlib.sha256()
    files = sorted([p for p in (src / 'tests').rglob('*.py')] + [p for p in (src / 'src').rglob('*.py')] +
                   [p for p in (src / 'qa').rglob('*.py')], key=lambda p: p.relative_to(src).as_posix())
    for p in files:
        h.update(p.relative_to(src).as_posix().encode() + b'\0' + R.sha(p).encode() + b'\n')
    return h.hexdigest()


def suite_env(src: Path, work: Path, env_bat: Path | None = None) -> dict:
    """The suite-of-record environment: minimal host variables, TEMP and profiles under `work`, offscreen Qt, OPENBLAS 1,
    PYTHONPATH = the extract's src; the private ATA env.bat (if given) is read for `set NAME=value` lines only."""
    env = {k: v for k, v in os.environ.items() if k.upper() in KEEP_ENV}
    for k, n in (('TEMP', 'tmp'), ('TMP', 'tmp'), ('TMPDIR', 'tmp'), ('STATEXPLORE_PROFILE_DIR', 'profile'),
                 ('STATEXPLORE_RECOVERY_DIR', 'recovery'), ('MPLCONFIGDIR', 'mpl')):
        d = work / n; d.mkdir(parents=True, exist_ok=True); env[k] = str(d)
    env.update(PYTHONNOUSERSITE='1', PYTHONUTF8='1', PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1',
               QT_QPA_PLATFORM='offscreen', OPENBLAS_NUM_THREADS='1', PYTHONPATH=str(src / 'src'))
    if env_bat is not None:
        for line in env_bat.read_text(encoding='utf-8', errors='replace').splitlines():
            s = line.strip()
            if s.lower().startswith('set ') and '=' in s:
                kv = s[4:].strip().strip('"')
                k, v = kv.split('=', 1)
                env[k.strip()] = v.strip().rstrip('\r')
    return env


def collect(python: str, src: Path, files: list[str], env: dict, log: Path) -> tuple[list[str], str | None]:
    if not files:
        return [], None
    p = subprocess.run([python, '-m', 'pytest', '--collect-only', '-q', '-p', 'no:cacheprovider', *files], cwd=str(src),
                       env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=3600)
    log.write_text(p.stdout + '\n--stderr--\n' + p.stderr, encoding='utf-8')
    nodes = [ln.strip() for ln in p.stdout.splitlines() if '::' in ln and not ln.startswith(('=', ' '))]
    err = None if p.returncode == 0 else f'pytest exit {p.returncode} (see {log.name})'
    return nodes, err


def freeze(src: Path, declared_path: Path, out: Path, python: str, work: Path, env_bat: Path | None = None) -> dict:
    files = sorted(p.relative_to(src).as_posix() for p in (src / 'tests').glob('test_*.py'))
    groups = R.suite_groups(files)
    R.check_suite_files(groups)
    ata = sorted(p.relative_to(src).as_posix() for p in (src / 'qa/ata_adapter/tests').glob('test_*.py'))
    groups[R.ATA_SUITE_STAGE] = ata
    declared = R.load_declared(declared_path)
    env = suite_env(src, work, env_bat)
    stages, errors, allnodes = {}, [], set()
    for st, fs in groups.items():
        nodes, err = collect(python, src, fs, env, work / f'collect_{st}.log')
        if err:
            errors.append(f'{st}: {err}')
        stages[st] = {'files': fs, 'nodes': nodes, 'count': len(nodes)}
        allnodes |= set(nodes)
    mandatory_empty = [s for s, v in stages.items() if not v['files'] and s.startswith('v160_')
                       and s[5:] not in R.PENDING_WS160 and s != 'v160_other']
    bad_decl = []
    import fnmatch
    for row in declared['skips']:
        n = row['node']
        # an exact node id first: parametrized ids contain '[' and are not patterns (found at the v1.6.0 freeze)
        hit = n in allnodes or (any(ch in n for ch in '*?[') and any(fnmatch.fnmatchcase(x, n) for x in allnodes))
        if not hit:
            bad_decl.append(n)
    roster = {'runner': R.VERSION, 'source_root': src.name, 'tree_sha256': tree_digest(src), 'stages': stages,
              'total': sum(v['count'] for v in stages.values()), 'declared_skips_sha256': R.sha(declared_path),
              'declared_skips': len(declared['skips']), 'collect_errors': errors,
              'mandatory_stages_empty': mandatory_empty, 'declarations_matching_nothing': bad_decl}
    out.write_text(json.dumps(roster, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    if errors or mandatory_empty or bad_decl:
        R.refuse('ROSTER_INVALID', f'collect errors {errors[:3]}, empty stages {mandatory_empty}, declarations matching '
                                   f'nothing {bad_decl[:5]} (roster written for diagnosis, NOT frozen)')
    return roster


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument('src', type=Path); a.add_argument('declared', type=Path); a.add_argument('out', type=Path)
    a.add_argument('--python', default=sys.executable); a.add_argument('--env-bat', type=Path); a.add_argument('--work', type=Path)
    a = a.parse_args(argv)
    work = a.work or a.out.parent / 'roster_work'
    try:
        r = freeze(a.src, a.declared, a.out, a.python, work, a.env_bat)
    except R.Refused as e:
        print(e); return 1
    print(f'ROSTER FROZEN: {r["total"]} node ids in {len(r["stages"])} stages; tree {r["tree_sha256"][:16]}; '
          f'{r["declared_skips"]} predeclared skips (SHA-256 {r["declared_skips_sha256"][:16]})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
