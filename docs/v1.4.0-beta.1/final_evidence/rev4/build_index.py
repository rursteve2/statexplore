"""Index pinned test functions (c311f9b tree) -> ids mentioned in name/docstring/comments + executed outcome."""
import ast, csv, io, json, re, sys, tokenize, pathlib
ROOT = pathlib.Path('/mnt/e/sx_pb_full2')
NODES = '/mnt/e/sx_pb_integ/docs/v1.4.0-beta.1/final_evidence/test_nodes_c311f9b.csv'
ID_RE = re.compile(r'\b(C\d{2}|P\d{2}|X\d{2}|[ABCD]-\d{2}|G\d{2}|NC\d{2}|ATA-W0\d|ATA-\d{3}|PF\d{3}[A-C]?|REQ-\d{2}|42A-\d{2}|EXT-A\d-\d{2})\b', re.I)
outcomes = {}
for r in csv.DictReader(open(NODES)):
    outcomes[r['node_id']] = r['outcome']
def base(nid): return re.sub(r'\[.*\]$', '', nid)
agg = {}
for nid, o in outcomes.items():
    agg.setdefault(base(nid), []).append(o)
index = []
files = sorted(ROOT.glob('tests/test_*.py')) + sorted(ROOT.glob('qa/ata_adapter/tests/test_*.py'))
for f in files:
    src = f.read_text(encoding='utf-8')
    rel = str(f.relative_to(ROOT))
    comments = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize.COMMENT:
                comments.setdefault(tok.start[0], []).append(tok.string)
    except tokenize.TokenError:
        pass
    tree = ast.parse(src)
    moddoc = ast.get_docstring(tree) or ''
    def walk(nodes, prefix):
        for n in nodes:
            if isinstance(n, ast.ClassDef):
                walk(n.body, prefix + n.name + '::')
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test'):
                doc = ast.get_docstring(n) or ''
                start = (n.decorator_list[0].lineno if n.decorator_list else n.lineno) - 3
                com = ' '.join(c for ln in range(max(start,1), n.end_lineno + 1) for c in comments.get(ln, []))
                body = ast.get_source_segment(src, n) or ''
                text = n.name + ' ' + doc + ' ' + com
                ids = sorted({m.upper() for m in ID_RE.findall(text)})
                nid = rel + '::' + prefix + n.name
                outs = agg.get(nid, [])
                index.append(dict(node=nid, file=rel, name=n.name, doc=doc[:400], comments=com[:400],
                                  ids=ids, outcomes=outs, body=body))
    walk(tree.body, '')
json.dump(index, open(sys.argv[1], 'w'), indent=0)
print(len(index), 'test functions;', sum(1 for i in index if i['outcomes']), 'with executed nodes;',
      sum(1 for i in index if i['file'].startswith('tests') and not i['outcomes']), 'tests/ functions with no executed node')
