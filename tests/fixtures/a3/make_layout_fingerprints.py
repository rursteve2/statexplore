"""Record the per-kind layout fingerprints of the CURRENT typed schema (AUD18-01) into layout_fingerprints.json.
Run only when a schema version is introduced (never to make a failing fingerprint test pass without a schema bump);
existing versions' entries are kept."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from statexplore.core import typed_result as tr  # noqa: E402
from test_alpha3_audit18 import layout_fingerprints  # noqa: E402

p = Path(__file__).with_name("layout_fingerprints.json")
data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
if tr.TYPED_SCHEMA in data:
    raise SystemExit(f"{tr.TYPED_SCHEMA} already recorded: a layout change needs a new schema version")
data[tr.TYPED_SCHEMA] = layout_fingerprints()
p.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")
print("recorded", tr.TYPED_SCHEMA, len(data[tr.TYPED_SCHEMA]))
