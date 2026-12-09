"""Expected per-parent subtest declaration of an adapter test tree, derived from its SOURCE (BETA3-AUD-03).

    python subtest_declaration.py <tests folder> <out.csv> [--prefix qa/ata_adapter/tests/]

The configured runner (run_configured_suite.bat) writes this declaration for the PINNED tree it tests and passes it to
tools/ata_junit_reconcile.py --subtests ... --require-subtest-declaration, so a current run's per-parent subtest split is
verified against the tested source, not taken from the record it is checking (beta.3 internal audit: a record with all
15 subtests under one parent, or the 11 / 4 split swapped, reconciled).

Rules (standard library `ast`; nothing is imported or executed): in every test_*.py, each `with self.subTest(...)` (or
`subtests.test(...)`) counts once per iteration of the `for` loops that enclose it inside its test function. A loop must
iterate over a literal tuple / list / set or `range(<int literals>)`; anything else cannot be derived and is refused
(exit 2, named file and line) rather than guessed. Output columns: node_id,count,evidence (the reconciler's declaration
format). Exit 0 = written; 2 = not derivable; 64 = usage.
"""
from __future__ import annotations

import ast
import csv
import sys
from pathlib import Path


class NotDerivable(Exception):
    pass


def _loop_count(node: ast.For, where: str) -> int:
    it = node.iter
    if isinstance(it, (ast.Tuple, ast.List, ast.Set)) and not any(isinstance(e, ast.Starred) for e in it.elts):
        return len(it.elts)
    if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == 'range' and not it.keywords \
            and 1 <= len(it.args) <= 3 and all(isinstance(a, ast.Constant) and type(a.value) is int for a in it.args):
        return len(range(*(a.value for a in it.args)))
    raise NotDerivable(f'{where}:{node.lineno}: a subTest loop iterates over {ast.unparse(it)!r}, which is not a literal '
                       'sequence or range(<int literals>)')


def _is_subtest(call: ast.AST) -> bool:
    if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
        return False
    f = call.func
    return (f.attr == 'subTest' and isinstance(f.value, ast.Name) and f.value.id == 'self') or \
        (f.attr == 'test' and isinstance(f.value, ast.Name) and f.value.id == 'subtests')


def _count(fn: ast.AST, where: str) -> tuple[int, list[str]]:
    total, ev = 0, []

    def walk(node: ast.AST, mult: int, loops: list[int]) -> None:
        nonlocal total
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                continue                                   # nested definitions are not this test's body
            if isinstance(child, (ast.With, ast.AsyncWith)):
                k = sum(1 for item in child.items if _is_subtest(item.context_expr))
                if k:
                    total += k * mult
                    ev.append(f'line {child.lineno}: {k} x ' + (' x '.join(map(str, loops)) or '1'))
            if isinstance(child, (ast.For, ast.AsyncFor)):
                if _has_subtest(child):
                    inner = _loop_count(child, where)
                    walk(child, mult * inner, loops + [inner])
                else:
                    walk(child, mult, loops)
                continue
            if isinstance(child, ast.While) and _has_subtest(child):
                raise NotDerivable(f'{where}:{child.lineno}: a subTest inside a while loop')
            walk(child, mult, loops)
    walk(fn, 1, [])
    return total, ev


def _has_subtest(node: ast.AST) -> bool:
    return any(isinstance(n, (ast.With, ast.AsyncWith)) and any(_is_subtest(i.context_expr) for i in n.items)
               for n in ast.walk(node))


def derive(tests_dir: Path, prefix: str = 'qa/ata_adapter/tests/') -> list[dict]:
    rows = []
    for f in sorted(tests_dir.rglob('test_*.py')):
        rel = f.relative_to(tests_dir).as_posix()
        tree = ast.parse(f.read_text(encoding='utf-8'), filename=rel)

        def visit(body, scope: list[str]) -> None:
            for node in body:
                if isinstance(node, ast.ClassDef):
                    visit(node.body, scope + [node.name])
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith('test') \
                        and _has_subtest(node):
                    n, ev = _count(node, rel)
                    rows.append({'node_id': f'{prefix}{rel}::' + '::'.join(scope + [node.name]), 'count': str(n),
                                 'evidence': f'derived from source {rel} ({"; ".join(ev)})'})
        visit(tree.body, [])
    return rows


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    prefix = 'qa/ata_adapter/tests/'
    if '--prefix' in argv:
        i = argv.index('--prefix')
        prefix = argv[i + 1]
        del argv[i:i + 2]
    if len(argv) != 2:
        print(__doc__.split('\n')[2].strip())
        return 64
    try:
        rows = derive(Path(argv[0]), prefix)
    except NotDerivable as e:
        print(f'subtest declaration NOT DERIVABLE: {e}')
        return 2
    with open(argv[1], 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, ['node_id', 'count', 'evidence'])
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f"{r['node_id']},{r['count']}")
    print(f'subtest declaration: {len(rows)} parent(s), {sum(int(r["count"]) for r in rows)} subtests')
    return 0


if __name__ == '__main__':
    sys.exit(main())
