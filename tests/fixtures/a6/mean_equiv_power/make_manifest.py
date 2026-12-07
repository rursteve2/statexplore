"""Write manifest.json for the A6-MEQ-1 reference campaign: SHA-256 of every fixture file and of every package installed
in the separate reference library (hash of the sorted (relative path, file SHA-256) list of the package directory).
Usage: python make_manifest.py <reference library> (run from anywhere; writes next to this file)."""
import hashlib
import json
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
lib = Path(sys.argv[1])


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pkg_hash(d: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(x for x in d.rglob("*") if x.is_file()):
        h.update(f"{f.relative_to(d).as_posix()}\t{sha(f)}\n".encode())
    return h.hexdigest()


def version(d: Path) -> str:
    for line in (d / "DESCRIPTION").read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("Version:"):
            return line.split(":", 1)[1].strip()
    return ""


session = dict(line.split("\t", 1) for line in (here / "r_session.tsv").read_text().splitlines() if "\t" in line)
manifest = {
    "campaign": "A6-MEQ-1",
    "purpose": "external reference for StatExplore mean equivalence (TOST) and noninferiority power / minimal n",
    "generator": "generate_reference.R",
    "command": "Rscript --vanilla generate_reference.R <separate reference library> <output directory>",
    "r_session": session,
    "reference_functions": ["PowerTOST::power.TOST(method = 'exact', logscale = FALSE)",
                            "PowerTOST::power.noninf(logscale = FALSE)", "PowerTOST::sampleN.TOST (cross-check)",
                            "TOSTER::power_t_TOST"],
    "files": {p.name: sha(p) for p in sorted(here.iterdir())
              if p.is_file() and p.name not in ("manifest.json",) and p.suffix in (".R", ".csv", ".tsv", ".md", ".py")},
    "reference_library_packages": {d.name: {"version": version(d), "sha256": pkg_hash(d)}
                                   for d in sorted(lib.iterdir()) if (d / "DESCRIPTION").is_file()},
}
(here / "manifest.json").write_bytes((json.dumps(manifest, indent=1, sort_keys=True) + "\n").encode())
print(len(manifest["files"]), "files,", len(manifest["reference_library_packages"]), "packages")
