"""SHA-256 of every file named by an ATA_* variable (os.pathsep lists included); run by run_configured_suite.bat."""
import hashlib
import os
from pathlib import Path

for k in sorted(v for v in os.environ if v.upper().startswith('ATA_')):
    for p in [x for x in os.environ[k].split(os.pathsep) if x]:
        f = Path(p)
        if f.is_file():
            h = hashlib.sha256()
            with open(f, 'rb') as fh:
                for b in iter(lambda: fh.read(1 << 20), b''):
                    h.update(b)
            print(f'{k}\t{h.hexdigest()}\t{f.name}\t{f.stat().st_size}')
        elif f.is_dir():
            print(f'{k}\t<folder>\t{f.name}')
