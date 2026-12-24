# PyInstaller spec — build with:  .venv\Scripts\python packaging\build.py
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

root = Path(SPECPATH).parent
# v1.6.0: the workstream registries (statexplore.extensions.ws_*, discovered with pkgutil) and the page / route modules
# they name as "module:callable" strings are never imported statically, so the analysis did not see them and the frozen
# program lacked most v1.6.0 analyses and workspaces. Collect every statexplore module explicitly.
_ALL = collect_submodules("statexplore", filter=lambda n: ".tests" not in n)
a = Analysis(
    [str(root / "packaging" / "launcher.py")],
    pathex=[str(root / "src")],
    datas=[(str(root / "src" / "statexplore" / "r" / "worker.R"), "statexplore/r"),
           (str(root / "src" / "statexplore" / "r" / "console_worker.R"), "statexplore/r"),
           # v1.5.0 Teaching Studio 2.0: the structured library's JSON content (lessons, exercises, references,
           # manifest); without it the frozen page fails closed ("The teaching library could not be loaded")
           (str(root / "src" / "statexplore" / "teaching_library" / "data"), "statexplore/teaching_library/data")],
    hiddenimports=["pyreadstat._readstat_parser", "openpyxl", "docx", "pyarrow", "statexplore.gui.main_window",
                   "statexplore.ata_pilot", "statexplore.ata_pilot_x19", "statexplore.ata_pilot_x20", "statexplore.ata_pilot_x21", "statexplore.ata_gui",
                   # v1.7.0 (acceptance P1): the SEM path diagram imports matplotlib lazily (viz/sem_diagram.py draw):
                   # the Figure API and the three file backends it saves through; mpl-data comes with matplotlib's hook
                   "matplotlib.figure", "matplotlib.backends.backend_agg", "matplotlib.backends.backend_svg",
                   "matplotlib.backends.backend_pdf"] + _ALL,
    # never exclude a module the app imports (tests/test_v170_integ_fx2_spec.py checks every import under src/)
    excludes=["tkinter", "pytest", "statsmodels"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="StatExplore", console=False)
coll = COLLECT(exe, a.binaries, a.datas, name="StatExplore")
