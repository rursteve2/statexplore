# Two builds of the same commit: why two files differ (MA-043)

Compared: the published build of v1.8.0 and a second build of the same commit `e94dbf2e`, made one day later on the same computer. Tool: `tools/release/build_difference.py` (reads only; exit status 0 only when every difference is one of the two classes below). Archive members and code objects were compared too.

**Result:** 11,201 files in both folders, the same list. 11,199 are equal byte for byte. The program code in the other two is also equal byte for byte. Only the link time and the order of an archive differ.

| File | First build (published) | Second build | What differs | What is equal |
|---|---|---|---|---|
| `StatExplore.exe` | `fa87218b…` | `d08a930c…` | 8 bytes of 27,341,503: the link time in the PE file header (0x108 to 0x10a) and in the debug directory (0x42ab4 to 0x42ab6): 2026-12-28 08:10:44 UTC and 2026-12-29 08:04:51 UTC. The PE checksum (0x158, 0x159) follows from it | With these three fields set to 0 the files are identical. This includes the start scripts and the program archive (PYZ) with 2,544 modules in the same order |
| `_internal/base_library.zip` | `9e29da88…` | `1255fe4d…` | the order of the 155 members; all 155 positions hold another member | the set of names; the bytes, date (1980-01-01), compression and attributes of every member |

**Are all code objects equal?** Yes, more strongly than asked: every compiled module has the same bytes in both builds. No order of a set inside a code object, no `.pyc` header and no embedded path differs.

## Cause

1. PyInstaller 6.22.3 writes the time of the build into the program file (`building/api.py`: `int(os.environ.get('SOURCE_DATE_EPOCH', time.time()))`) and then computes the checksum.
2. `base_library.zip` is written in the order of the module graph. This order starts from `PY3_BASE_MODULES`, a Python `set` of names (`compat.py`, used in `depend/analysis.py`, `_analyze_base_modules`). Python orders a set of strings by a hash that changes with every process unless `PYTHONHASHSEED` is fixed. The program reads members by name, so the order has no effect on it.

## Smallest change that makes the folder reproducible (not applied)

In `packaging/build.py`, `main()`, give the PyInstaller process two environment variables:

```python
epoch = subprocess.run(["git", "show", "-s", "--format=%ct", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
subprocess.run([sys.executable, "-m", "PyInstaller", ...], check=True,
               env={**os.environ, "PYTHONHASHSEED": "0", "SOURCE_DATE_EPOCH": epoch})
```

The variables must be set for the new process; setting `PYTHONHASHSEED` inside a running Python has no effect. The link time then shows the commit, not the day of the build.

**Tested on a small program** (one file, same Python and PyInstaller, 51 files, each build in another folder):

| Builds | Files with other bytes |
|---|---|
| two builds without the variables | the same two: the program file and `base_library.zip` |
| two builds with both variables | none |

The full StatExplore build was not repeated with this change.

## Not covered by this change

The portable ZIP and the installer also differ as files. The two portable ZIPs have the same 12,887 entries in the same order; the content differs only in the two files above, and 2,340 entries carry another modification time, because the build creates them new. A ZIP with the same bytes would need fixed times in the ZIP step as well. The content of the two installers was not compared.
