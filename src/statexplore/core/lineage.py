"""D01 (v1.6.0): versioned derived-variable lineage (a DAG over the dataset's variables).

Imported data are immutable (core.dataset). Every derived variable created in v1.6.0 gets a LineageNode recording what
was derived from what: the closed operation and its settings, the source variable ids and (for derived sources) the
node they were taken from, SHA-256 digests of the source columns and of the output over the row-id vector, the row
mapping, the eligible-sample digest (D04), a timestamp, the dependencies and whether the user confirmed it.

Rules (docs/v1.6.0/binding/CONTRACTS.md §1 D01):
- a node is immutable; re-deriving creates a NEW version (the old node stays in the history);
- a source change is detected by digest and marks the node STALE; nothing is ever refreshed silently, and a stale
  variable is refused for new analyses (`d01.derive.stale_source`) until the user re-derives it; past results keep
  the values they were fitted on (results are immutable records);
- cycles are refused (`d01.derive.cycle`); the operation list is closed (`d01.derive.free_formula`);
- names are compared case-insensitively after Unicode NFC normalisation against the reserved names, the imported
  variables and every other variable (`d01.derive.reserved_name` / `d01.derive.overwrite_source`).

Digest layout `sx-lineage-digest/1` (documented so an oracle can recompute it independently, PF105 README):
SHA-256 of b"sx-lineage-digest/1\\n" + <q n + <q row ids; per column b"C" + name + b"\\n", then numeric: b"N" + null
bitmap (numpy packbits, MSB first) + <d values (nulls as 0.0); text: b"T" + per value 0x00 (missing) or 0x01 + <I
UTF-8 length + UTF-8 bytes.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
import struct
import unicodedata
from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING, Any, Iterable

import numpy as np
import pandas as pd

if TYPE_CHECKING:   # pragma: no cover
    from .dataset import Dataset
    from .derive import DerivedSpec

LINEAGE_SCHEMA = "sx-lineage/1"
READABLE_LINEAGE = (LINEAGE_SCHEMA,)
DIGEST_TAG = b"sx-lineage-digest/1\n"
# roster D01 names + the export / worker metadata columns (codegen ROW_COLUMN, holdout split, MI long format)
RESERVED_NAMES = (".imp", ".id", ".sx_imp", ".sx_id", "row_id", "sx_row", "sx_rowid", "sx_split", "sx_imp")

CURRENT, STALE, UNTRACKED = "current", "stale", "untracked"


class LineageError(ValueError):
    """A lineage payload this version cannot read (newer schema or malformed): refused, never partially read."""


def norm_name(name: str) -> str:
    """Comparison key of a variable name: NFC, surrounding white space removed, case-folded."""
    return unicodedata.normalize("NFC", str(name)).strip().casefold()


def numeric_looking(name: str) -> bool:
    t = str(name).strip()
    try:
        float(t)
    except ValueError:
        return False
    return True


# ---- digests ---------------------------------------------------------------------------------------------------------

def row_ids(index: pd.Index) -> np.ndarray:
    if not pd.api.types.is_integer_dtype(index):
        raise LineageError("row ids must be integers (the dataset's row index)")
    return np.asarray(index, dtype="<i8")


def _is_numeric(col: pd.Series) -> bool:
    return (pd.api.types.is_numeric_dtype(col) or pd.api.types.is_bool_dtype(col)) and \
        not pd.api.types.is_datetime64_any_dtype(col)


def columns_digest(columns: Iterable[tuple[str, pd.Series]], ids: np.ndarray) -> str:
    h = hashlib.sha256(DIGEST_TAG)
    ids = np.asarray(ids, dtype="<i8")
    h.update(struct.pack("<q", len(ids)))
    h.update(ids.tobytes())
    for name, col in columns:
        if len(col) != len(ids):
            raise LineageError(f"column {name!r} has {len(col)} values for {len(ids)} rows")
        h.update(b"C" + str(name).encode("utf-8") + b"\n")
        if _is_numeric(col):
            arr = col.to_numpy(dtype="float64", na_value=np.nan).copy()
            null = np.isnan(arr)
            arr[null] = 0.0
            h.update(b"N")
            h.update(np.packbits(null).tobytes())
            h.update(arr.astype("<f8").tobytes())
        else:
            h.update(b"T")
            for v in col.to_numpy(dtype=object):
                if v is None or v is pd.NA or (isinstance(v, float) and math.isnan(v)):
                    h.update(b"\x00")
                else:
                    if pd.api.types.is_datetime64_any_dtype(col) or isinstance(v, pd.Timestamp):
                        v = pd.Timestamp(v).isoformat()
                    b = str(v).encode("utf-8")
                    h.update(b"\x01" + struct.pack("<I", len(b)) + b)
    return h.hexdigest()


def mask_digest(mask: pd.Series) -> str:
    """Digest of a row set (the eligible / analysed sample): the row ids where `mask` is True."""
    ids = np.asarray(mask.index[np.asarray(mask, dtype=bool)], dtype="<i8")
    return hashlib.sha256(b"sx-lineage-sample/1\n" + struct.pack("<q", len(ids)) + ids.tobytes()).hexdigest()


def spec_inputs(spec: "DerivedSpec") -> list[str]:
    """Every variable a derivation reads: its sources, a grouping key and the variables of its eligibility filters."""
    out = list(spec.sources)
    p = spec.params or {}
    if p.get("group"):
        out.append(p["group"])
    for f in p.get("eligible") or []:
        out.append(f["variable"])
    return list(dict.fromkeys(out))


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


# ---- nodes -----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class LineageNode:
    node_id: str
    name: str
    version: int
    op: str
    params: dict[str, Any]
    source_ids: tuple[str, ...]              # variable names read (sources, group key, eligibility variables)
    source_nodes: tuple[str | None, ...]     # node id of each derived source at derivation time; None = imported
    source_digest: str
    output_digest: str
    row_map: str                             # digest of the row-id vector the output is aligned to (1:1 here)
    sample_digest: str                       # digest of the eligible rows (D04); "" when the op uses every row
    created: str
    confirmed_by_user: bool
    label: str = ""
    app_version: str = ""
    schema: str = LINEAGE_SCHEMA
    supersedes: str | None = None            # node id of the previous version
    extra: dict[str, Any] = field(default_factory=dict)   # op-specific facts (e.g. scale definition id / digest)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["source_ids"], d["source_nodes"] = list(self.source_ids), list(self.source_nodes)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "LineageNode":
        if not isinstance(d, dict) or d.get("schema") not in READABLE_LINEAGE:
            raise LineageError(f"lineage node schema {d.get('schema') if isinstance(d, dict) else None!r} is not "
                               "readable by this version")
        known = set(cls.__dataclass_fields__)
        unknown = set(d) - known
        if unknown:   # never drop fields this version does not understand
            raise LineageError(f"lineage node has unknown fields {sorted(unknown)}")
        d = dict(d)
        d["source_ids"], d["source_nodes"] = tuple(d["source_ids"]), tuple(d["source_nodes"])
        node = cls(**d)
        if node.node_id != node_identity(node):
            raise LineageError(f"lineage node {node.name!r} v{node.version} does not match its identity (edited)")
        return node


def node_identity(node: LineageNode) -> str:
    d = node.to_dict()
    d.pop("node_id")
    return hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()[:24]


# ---- the DAG ---------------------------------------------------------------------------------------------------------

class Lineage:
    """All lineage nodes of a dataset (history included) and the current version of each derived variable."""

    def __init__(self) -> None:
        self.nodes: dict[str, LineageNode] = {}
        self.current: dict[str, str] = {}

    def __bool__(self) -> bool:
        return bool(self.nodes)

    def node(self, name: str) -> LineageNode | None:
        nid = self.current.get(name)
        return self.nodes.get(nid) if nid else None

    def history(self, name: str) -> list[LineageNode]:
        return sorted((n for n in self.nodes.values() if n.name == name), key=lambda n: n.version)

    def next_version(self, name: str) -> int:
        return max((n.version for n in self.history(name)), default=0) + 1

    def install(self, node: LineageNode) -> None:
        if node.node_id in self.nodes and self.nodes[node.node_id] != node:
            raise LineageError("node id collision")
        self.nodes[node.node_id] = node
        self.current[node.name] = node.node_id

    def detach(self, name: str) -> str | None:
        return self.current.pop(name, None)

    # -- graph checks --
    @staticmethod
    def would_cycle(derived: dict[str, "DerivedSpec"], name: str, inputs: list[str]) -> list[str] | None:
        """The dependency path name -> ... -> name that deriving `name` from `inputs` would create, else None."""
        graph = {k: spec_inputs(v) for k, v in derived.items()}
        graph[name] = list(inputs)
        stack, seen = [(name, [name])], set()
        while stack:
            cur, path = stack.pop()
            for nxt in graph.get(cur, []):
                if nxt == name:
                    return path + [name]
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append((nxt, path + [nxt]))
        return None

    @staticmethod
    def topological(derived: dict[str, "DerivedSpec"]) -> list[str]:
        """Derived names in dependency order (Kahn); LineageError on a cycle."""
        deps = {k: [s for s in spec_inputs(v) if s in derived] for k, v in derived.items()}
        out, ready = [], [k for k, d in deps.items() if not d]
        indeg = {k: len(d) for k, d in deps.items()}
        users: dict[str, list[str]] = {}
        for k, d in deps.items():
            for s in d:
                users.setdefault(s, []).append(k)
        while ready:
            k = ready.pop(0)
            out.append(k)
            for u in users.get(k, []):
                indeg[u] -= 1
                if indeg[u] == 0:
                    ready.append(u)
        if len(out) != len(deps):
            raise LineageError(f"cycle among derived variables {sorted(set(deps) - set(out))}")
        return out

    # -- status --
    def status(self, ds: "Dataset", name: str, _seen: set[str] | None = None) -> tuple[str, list[str]]:
        """(CURRENT | STALE | UNTRACKED, reasons) of a derived variable, computed from the data now."""
        node = self.node(name)
        if node is None:
            return UNTRACKED, ["no lineage recorded (derived before v1.6.0)"]
        seen = (_seen or set()) | {name}
        reasons = []
        ids = row_ids(ds.raw.index)
        try:
            now = columns_digest([(s, ds.analysis_column(s)) for s in node.source_ids], ids)
        except Exception as e:   # noqa: BLE001 - a missing / unreadable source is a stale input, reported
            now = f"unavailable: {e}"
        if now != node.source_digest:
            reasons.append("a source variable's values or missing-value coding changed since the derivation")
        for s, nid in zip(node.source_ids, node.source_nodes):
            if nid is not None and self.current.get(s) != nid:
                reasons.append(f"source {s!r} was re-derived or removed (new version)")
            if s in ds.derived and s not in seen and self.status(ds, s, seen)[0] == STALE:
                reasons.append(f"source {s!r} is itself stale")
        if columns_digest([(name, ds.column(name))], ids) != node.output_digest:
            reasons.append("the stored values differ from the confirmed derivation (recomputed under changed inputs)")
        return (STALE if reasons else CURRENT), reasons

    def to_payload(self) -> dict[str, Any]:
        return {"schema": LINEAGE_SCHEMA, "nodes": [n.to_dict() for n in self.nodes.values()],
                "current": dict(self.current)}

    @classmethod
    def from_payload(cls, payload: Any) -> "Lineage":
        if not isinstance(payload, dict) or payload.get("schema") not in READABLE_LINEAGE:
            raise LineageError(f"lineage schema {payload.get('schema') if isinstance(payload, dict) else None!r} is "
                               "not readable by this version (saved by a newer StatExplore?)")
        out = cls()
        for d in payload.get("nodes") or []:
            n = LineageNode.from_dict(d)
            out.nodes[n.node_id] = n
        for name, nid in (payload.get("current") or {}).items():
            if nid not in out.nodes or out.nodes[nid].name != name:
                raise LineageError(f"lineage current version of {name!r} points to an unknown node")
            out.current[name] = nid
        return out


def make_node(ds: "Dataset", spec: "DerivedSpec", values: pd.Series, *, confirmed: bool, label: str,
              sample_mask: pd.Series | None, supersedes: str | None, extra: dict[str, Any] | None = None
              ) -> LineageNode:
    from .. import __version__

    lin: Lineage = ds.lineage
    inputs = spec_inputs(spec)
    ids = row_ids(ds.raw.index)
    tmp = LineageNode(
        node_id="", name=spec.name, version=lin.next_version(spec.name), op=spec.op,
        params=json.loads(json.dumps(spec.to_dict()["params"], allow_nan=False)), source_ids=tuple(inputs),
        source_nodes=tuple(lin.current.get(s) if s in ds.derived else None for s in inputs),
        source_digest=columns_digest([(s, ds.analysis_column(s)) for s in inputs], ids),
        output_digest=columns_digest([(spec.name, values)], ids),
        row_map=hashlib.sha256(b"sx-lineage-rows/1\n" + ids.tobytes()).hexdigest(),
        sample_digest=mask_digest(sample_mask) if sample_mask is not None else "",
        created=_now(), confirmed_by_user=bool(confirmed), label=label, app_version=__version__,
        supersedes=supersedes, extra=dict(extra or {}))
    return LineageNode(**{**tmp.__dict__, "node_id": node_identity(tmp)})
