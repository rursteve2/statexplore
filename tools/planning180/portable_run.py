"""Run a script against the statexplore bytecode embedded in the PUBLISHED StatExplore.exe (not the source tree)."""
import sys, hashlib, importlib.abc, importlib.util, runpy, os
from pathlib import Path
APP = Path(os.environ["SX_APP"])   # folder of the unpacked v1.7.1 portable
EXE = APP / "StatExplore.exe"
assert hashlib.sha256(EXE.read_bytes()).hexdigest() == "87e5f199cd6b68420e68c7ab15d1a5fd8d079fd871ca963b7829f7c91a00727d"
from PyInstaller.archive.readers import CArchiveReader
car = CArchiveReader(str(EXE)); pyz = car.open_embedded_archive(next(n for n in car.toc if n.upper().endswith(".PYZ")))
class F(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] != "statexplore" or name not in pyz.toc: return None
        pkg = pyz.toc[name][0] in (1, 3) or any(k.startswith(name + ".") for k in pyz.toc)
        origin = APP / "_internal" / Path(*name.split(".")) / "__init__.py" if pkg else (APP / "_internal" / Path(*name.split("."))).with_suffix(".py")
        s = importlib.util.spec_from_loader(name, self, origin=str(origin), is_package=pkg)
        if pkg: s.submodule_search_locations = [str(origin.parent)]
        s.has_location = True
        return s
    def create_module(self, spec): return None
    def exec_module(self, mod): exec(pyz.extract(mod.__name__), mod.__dict__)
sys.meta_path.insert(0, F())
sys.path = [p for p in sys.path if "sx71_dev" not in p]
import statexplore
print("code from", type(statexplore.__loader__).__name__, "of the published exe;", len([k for k in pyz.toc if k.startswith("statexplore")]), "modules")
sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[1])))
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
