"""tools/release/evidence_crosswalk.py (A180-03): a pair passes only when nothing but redacted fields differs."""
import hashlib
import importlib.util
import io
import sys
import zipfile
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "tools" / "release" / "evidence_crosswalk.py"
_S = importlib.util.spec_from_file_location("sx_evidence_crosswalk", _P)
cw = importlib.util.module_from_spec(_S)
sys.modules[_S.name] = cw
_S.loader.exec_module(cw)

ORIG = (b'<testsuites><testsuite name="pytest" tests="2" hostname="PROBEHOST9"><testcase classname="t" name="a" time="0.1"/>'
        b'<testcase classname="t" name="b"><skipped message="C:\\Users\\probeuser\\x"/></testcase></testsuite></testsuites>')
PUB = ORIG.replace(b"PROBEHOST9", b"REDACTED-COMPUTER").replace(b"probeuser", b"REDACTED-USER")


def _zip(xml):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("j/a.xml", xml)
        z.writestr("SHA256SUMS.txt", hashlib.sha256(xml).hexdigest() + "  j/a.xml\n")
    return b.getvalue()


def _run(tmp_path, o, p, ext):
    (tmp_path / f"o{ext}").write_bytes(o)
    (tmp_path / f"p{ext}").write_bytes(p)
    rec = tmp_path / "tracker.csv"
    rec.write_text(f"id,evidence\nMA-1,{hashlib.sha256(o).hexdigest()}\nMA-2,-\n", encoding="utf-8")
    out = tmp_path / "out.csv"
    code = cw.main(["--pair", str(tmp_path / f"o{ext}"), str(tmp_path / f"p{ext}"), "--cite", str(rec), "--out", str(out)])
    return code, out.read_text(encoding="utf-8")


@pytest.mark.parametrize("ext", [".xml", ".zip"])
def test_redacted_pair_passes_and_names_no_value(tmp_path, ext):
    o, p = (ORIG, PUB) if ext == ".xml" else (_zip(ORIG), _zip(PUB))
    code, text = _run(tmp_path, o, p, ext)
    assert code == 0
    assert "testsuite@hostname REDACTED-COMPUTER=1" in text and "skipped@message REDACTED-USER=1" in text
    assert "tracker.csv: MA-1" in text and "MA-2" not in text
    assert "PROBEHOST9" not in text and "probeuser" not in text


@pytest.mark.parametrize("a,b", [(b'name="b"', b'name="c"'), (b"<skipped", b"<failure"), (b'time="0.1"', b'time="0.2"'),
                                 (b"\\x", b"\\y"), (b"</testsuites>", b"</testsuites> ")])
@pytest.mark.parametrize("ext", [".xml", ".zip"])
def test_any_other_change_fails(tmp_path, a, b, ext):
    bad = PUB.replace(a, b)
    assert bad != PUB
    o, p = (ORIG, bad) if ext == ".xml" else (_zip(ORIG), _zip(bad))
    assert _run(tmp_path, o, p, ext)[0] == 1


def test_a_token_that_hides_a_separator_or_a_stale_manifest_fails(tmp_path):
    assert _run(tmp_path, ORIG, ORIG.replace(b"C:\\Users\\probeuser", b"REDACTED-USER"), ".xml")[0] == 1
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("j/a.xml", PUB)
        z.writestr("SHA256SUMS.txt", "0" * 64 + "  j/a.xml\n")
    assert _run(tmp_path, _zip(ORIG), buf.getvalue(), ".zip")[0] == 1
