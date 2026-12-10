"""Expected per-parent subtest declaration of an adapter test tree, derived from its SOURCE (BETA3-AUD-03, BETA3-RA-08 /
RA-12).

    python subtest_declaration.py <tests folder> <out.csv> [--prefix qa/ata_adapter/tests/]

The configured runner (run_configured_suite.bat) writes this declaration for the PINNED tree it tests and passes it to
tools/ata_junit_reconcile.py --subtests ... --require-subtest-declaration, so a current run's per-parent subtest split and
subtest ids are verified against the tested source, not taken from the record they are checking.

Nothing is imported or executed (standard library `ast`). The deriver counts only shapes whose subtests it can state
EXACTLY and refuses everything else (exit 2, named file:line) - it never guesses (beta.3 re-audit BETA3-RA-08):

  parent      a method named test* of a module-level class whose only base is unittest.TestCase / TestCase (no metaclass,
              no other class of the module derives from it, decorators only unittest.skip / skipIf / skipUnless), or an
              undecorated module-level function test*(subtests) - in a module pytest collects by default (test_*.py /
              *_test.py, outside the default norecursedirs such as build/ or .*); not async
  subtest     `with self.subTest(...)` (or `with subtests.test(...)`) as the FIRST item of a with statement; reached only
              through `for` loops over a literal tuple / list (no starred element) or range(<int literals>) - no else
              clause - and enclosing subTest blocks
  refused     a subTest under if / try / while / match / another with / a for-else; break, continue, return or yield in
              such a test; skipTest / pytest.skip / pytest.xfail calls in it; expectedFailure; inheritance and mixins;
              helper methods, aliases (st = self.subTest), receivers other than self, nested functions, the subtests
              fixture under another name or with parametrize; set literals; subtests in a module pytest does not collect;
              a file that is not valid Python (syntax error, undeclared non-UTF-8 bytes); a missing tests folder
  ids         the description pytest 9 records for each subtest ("[msg] (k=v, ...)", v = repr of the value, enclosing
              subTest parameters LAST (see below); "(<subtest>)" without any; repeated descriptions numbered "#2", "#3" as the
              sx_subtest_record plugin does). Message and parameter values must be str / int / bool / None literals
              (directly or bound by the loop; an int whose repr exceeds 40 characters is refused: pytest shortens it);
              anything else is refused. BETA3-RB-09: nested subTest parameters are listed as unittest's
              _OrderedChainMap iterates them - the INNERMOST subTest's keys first, then the enclosing ones not already
              named (the inner value wins); verified against a real pytest run with the sx_subtest_record plugin.
  refused too a loop variable (or any name used in a subtest value) that is also assigned elsewhere in the test
              (v = v * 10, v += 1, with ... as v); a class-body alias of a test (test_y = test_x) or any class-body
              name test* / __test__; __test__ anywhere in the module; a parent name defined twice at module level.

Output columns: node_id,count,evidence,ids (ids = JSON list; the reconciler's declaration format). Exit 0 = written;
2 = not derivable (no file is written); 64 = usage.
"""
from __future__ import annotations

import ast
import csv
import fnmatch
import json
import sys
from collections import Counter
from pathlib import Path

NORECURSE = ('*.egg', '.*', '_darcs', 'build', 'CVS', 'dist', 'node_modules', 'venv', '{arch}')   # pytest defaults
SKIP_DECORATORS = ('skip', 'skipIf', 'skipUnless')
STOP_CALLS = ('skipTest', 'skip', 'xfail', 'exit')      # self.skipTest / pytest.skip / pytest.xfail / pytest.exit
SCALARS = (str, int, bool, type(None))


class NotDerivable(Exception):
    pass


def _is_subtest(call: ast.AST, fixture: bool) -> bool:
    if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute) or \
            not isinstance(call.func.value, ast.Name):
        return False
    f = call.func
    return (f.attr, f.value.id) == (('test', 'subtests') if fixture else ('subTest', 'self'))


def _refs(node: ast.AST):
    """Every reference to the subtest machinery: .subTest attributes, the name / parameter 'subtests'."""
    for n in ast.walk(node):
        if isinstance(n, ast.Attribute) and n.attr == 'subTest' or isinstance(n, ast.Name) and n.id == 'subtests' \
                or isinstance(n, ast.arg) and n.arg == 'subtests':
            yield n


def _has_refs(node: ast.AST) -> bool:
    return next(_refs(node), None) is not None


def _call_name(d: ast.AST) -> str:
    d = d.func if isinstance(d, ast.Call) else d
    return d.attr if isinstance(d, ast.Attribute) else d.id if isinstance(d, ast.Name) else '?'


def _literal(node: ast.AST, where: str):
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant) \
            and type(node.operand.value) is int:
        if len(repr(-node.operand.value)) > 40:      # pytest's saferepr shortens long ints (maxlong)
            raise NotDerivable(f'{where}:{node.lineno}: an int subtest value longer than 40 digits (pytest shortens it)')
        return -node.operand.value
    if isinstance(node, ast.Constant) and type(node.value) in SCALARS:
        if type(node.value) is int and len(repr(node.value)) > 40:     # pytest's saferepr shortens long ints (maxlong)
            raise NotDerivable(f'{where}:{node.lineno}: an int subtest value longer than 40 digits (pytest shortens it)')
        return node.value
    raise NotDerivable(f'{where}:{getattr(node, "lineno", "?")}: subtest value {ast.unparse(node)!r} is not a str / int / '
                       'bool / None literal (its recorded id cannot be stated exactly)')


def _iterations(loop: ast.For, where: str) -> list:
    """The AST element of each iteration of a literal loop (constants for range)."""
    it = loop.iter
    if isinstance(it, (ast.Tuple, ast.List)) and not any(isinstance(e, ast.Starred) for e in it.elts):
        return list(it.elts)
    if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == 'range' and not it.keywords \
            and 1 <= len(it.args) <= 3:
        try:
            args = [_literal(a, where) for a in it.args]
        except NotDerivable:
            args = None
        if args and all(type(a) is int for a in args) and (len(args) < 3 or args[2] != 0):
            return [ast.Constant(v) for v in range(*args)]
    raise NotDerivable(f'{where}:{loop.lineno}: a subTest loop iterates over {ast.unparse(it)!r}, which is not a literal '
                       'tuple / list or range(<int literals>)')


def _bind(target: ast.AST, value: ast.AST, env: dict, where: str) -> None:
    if isinstance(target, ast.Name):
        env[target.id] = value
    elif isinstance(target, (ast.Tuple, ast.List)) and isinstance(value, (ast.Tuple, ast.List)) \
            and len(target.elts) == len(value.elts) and not any(isinstance(e, ast.Starred) for e in target.elts):
        for t, v in zip(target.elts, value.elts):
            _bind(t, v, env, where)
    else:
        raise NotDerivable(f'{where}:{target.lineno}: loop target {ast.unparse(target)!r} cannot be bound to '
                           f'{ast.unparse(value)!r} exactly')


def _value(node: ast.AST, env: dict, where: str):
    if isinstance(node, ast.Name):
        if node.id not in env:
            raise NotDerivable(f'{where}:{node.lineno}: subtest value {node.id!r} is not a loop variable bound to a literal')
        return _literal(env[node.id], where)
    return _literal(node, where)


def _description(call: ast.Call, env: dict, outer: dict, where: str, fixture: bool) -> tuple[str, dict]:
    """pytest 9 SubtestReport._sub_test_description: '[msg] (k=v, ...)' with v = saferepr(value); unittest passes the
    chained parameters (unittest._OrderedChainMap: the inner subTest's keys first, then the enclosing keys not already
    named; the inner value wins) - BETA3-RB-09."""
    if len(call.args) > 1 or any(k.arg is None for k in call.keywords):
        raise NotDerivable(f'{where}:{call.lineno}: subTest call {ast.unparse(call)!r} has several positional '
                           'arguments or **kwargs')
    kw = {k.arg: k.value for k in call.keywords}
    msg = _value(call.args[0], env, where) if call.args else None
    if 'msg' in kw:
        msg = _value(kw.pop('msg'), env, where)
    params = {}
    for k, v in kw.items():
        params[k] = _value(v, env, where)
    if not fixture:
        for k, v in outer.items():
            params.setdefault(k, v)
    parts = [] if msg is None else [f'[{msg}]']
    if params:
        reprs = {k: repr(v) for k, v in params.items()}
        if any(len(r) > 200 for r in reprs.values()):
            raise NotDerivable(f'{where}:{call.lineno}: a subtest value repr exceeds 200 characters (pytest shortens it)')
        parts.append('(' + ', '.join(f'{k}={r}' for k, r in reprs.items()) + ')')
    return ' '.join(parts) or '(<subtest>)', params


class _Count:
    """The subtest descriptions of one test function, in execution order, or NotDerivable."""

    def __init__(self, fn: ast.FunctionDef, where: str, fixture: bool):
        self.where, self.fixture, self.ids, self.used = where, fixture, [], set()
        for n in (m for st in fn.body for m in ast.walk(st)):       # the body (decorators are checked by the caller)
            if n is not fn and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                if _has_refs(n):
                    raise NotDerivable(f'{where}:{n.lineno}: subtests inside a nested definition')
                continue
            if isinstance(n, (ast.Break, ast.Continue, ast.Return, ast.Yield, ast.YieldFrom, ast.Await)):
                if not self._nested(fn, n):
                    raise NotDerivable(f'{where}:{n.lineno}: {type(n).__name__.lower()} in a test with subtests (the '
                                       'number of subtests run cannot be stated exactly)')
            if isinstance(n, ast.Call) and _call_name(n) in STOP_CALLS and not self._nested(fn, n):
                raise NotDerivable(f'{where}:{n.lineno}: {ast.unparse(n.func)}() in a test with subtests (a skipped or '
                                   'stopped subtest is not a modelled outcome shape)')
        self.looked, self.loop_targets = {}, set()      # names read as subtest values; Name nodes bound by a counted loop
        for st in fn.body:
            self._stmt(st, {}, {})
        # BETA3-RB-09: a name read as a subtest value must be bound ONLY by its counted loop (v = v * 10, v += 1,
        # with ... as v, another loop over v would change the recorded id)
        for n in (m for st in fn.body for m in ast.walk(st)):
            if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)) and n.id in self.looked \
                    and id(n) not in self.loop_targets and not self._nested(fn, n):
                raise NotDerivable(f'{where}:{n.lineno}: {n.id!r} is used as a subtest value and also assigned in the test '
                                   '(the recorded id cannot be stated exactly)')

    @staticmethod
    def _nested(fn: ast.AST, target: ast.AST) -> bool:
        """True when target lies inside a definition nested in fn (its own scope)."""
        for n in ast.walk(fn):
            if n is not fn and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)) \
                    and any(m is target for m in ast.walk(n)):
                return True
        return False

    def _stmt(self, st: ast.stmt, env: dict, outer: dict) -> None:
        if not _has_refs(st) or isinstance(st, (ast.FunctionDef, ast.ClassDef)):
            return
        if isinstance(st, ast.For):
            if st.orelse:
                raise NotDerivable(f'{self.where}:{st.lineno}: a subTest loop with an else clause')
            self.loop_targets.update(id(n) for n in ast.walk(st.target))
            for el in _iterations(st, self.where):
                e = dict(env)
                _bind(st.target, el, e, self.where)
                for s in st.body:
                    self._stmt(s, e, outer)
            return
        if isinstance(st, ast.With):
            first, rest = st.items[0], st.items[1:]
            if not _is_subtest(first.context_expr, self.fixture) or first.optional_vars is not None \
                    or any(_has_refs(i.context_expr) for i in rest):
                raise NotDerivable(f'{self.where}:{st.lineno}: subtests under a with statement whose first item is not '
                                   'the one subTest call')
            for n in ast.walk(first.context_expr):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                    self.looked.setdefault(n.id, n.lineno)
            desc, params = _description(first.context_expr, env, outer, self.where, self.fixture)
            self.ids.append(desc)
            self.used.add(id(first.context_expr.func))
            for s in st.body:
                self._stmt(s, env, outer if self.fixture else params)
            return
        raise NotDerivable(f'{self.where}:{st.lineno}: a subTest under {type(st).__name__.lower()} (reached conditionally '
                           'or a variable number of times)')


def _number(ids: list[str]) -> list[str]:
    """'#2', '#3' for repeated descriptions under one parent (as tools/ata_configured/sx_subtest_record.py records)."""
    seen: Counter = Counter()
    out = []
    for d in ids:
        seen[d] += 1
        out.append(d if seen[d] == 1 else f'{d} #{seen[d]}')
    return out


def _collected(rel: str) -> bool:
    parts = rel.split('/')
    return (fnmatch.fnmatch(parts[-1], 'test_*.py') or fnmatch.fnmatch(parts[-1], '*_test.py')) and \
        not any(fnmatch.fnmatch(d, pat) for d in parts[:-1] for pat in NORECURSE)


def _parse(f: Path, rel: str) -> ast.Module:
    try:
        return ast.parse(f.read_bytes(), filename=rel)          # bytes: BOM / coding cookie as Python reads them
    except (SyntaxError, ValueError) as e:
        raise NotDerivable(f'{rel}: not valid Python source ({type(e).__name__}: {e})') from None


def _module(tree: ast.Module, rel: str, prefix: str) -> list[dict]:
    rows, used = [], set()
    dunder = next((n for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == '__test__'
                   or isinstance(n, ast.Attribute) and n.attr == '__test__'), None)
    if dunder is not None and _has_refs(tree):      # BETA3-RB-09: __test__ changes what pytest collects
        raise NotDerivable(f'{rel}:{dunder.lineno}: __test__ in a module with subtests (collection is not the source)')
    defined = Counter(t.id if isinstance(t, ast.Name) else t.name for n in tree.body for t in (
        [n] if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else
        n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, (ast.AnnAssign, ast.AugAssign)) else [])
        if isinstance(t, (ast.Name, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)))
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    names = Counter(c.name for c in classes)
    bases = {ast.unparse(b) for c in classes for b in c.bases}
    assigned = Counter(t.id for n in tree.body if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign))
                       for t in (n.targets if isinstance(n, ast.Assign) else [n.target]) if isinstance(t, ast.Name))
    skip_alias = {n.targets[0].id for n in tree.body if isinstance(n, ast.Assign) and len(n.targets) == 1
                  and isinstance(n.targets[0], ast.Name) and assigned[n.targets[0].id] == 1
                  and isinstance(n.value, ast.Call) and _call_name(n.value) in SKIP_DECORATORS}

    def skip_deco(d: ast.AST) -> bool:
        """unittest.skip / skipIf / skipUnless(...), or a module name assigned once to such a call (need_x = ...)."""
        return isinstance(d, ast.Name) and d.id in skip_alias or isinstance(d, ast.Call) and \
            _call_name(d) in SKIP_DECORATORS

    def emit(fn, scope, fixture):
        c = _Count(fn, rel, fixture)
        used.update(c.used)
        ids = _number(c.ids)
        rows.append({'node_id': f'{prefix}{rel}::' + '::'.join(scope + [fn.name]), 'count': str(len(ids)),
                     'evidence': f'derived from source {rel}:{fn.lineno} ({len(ids)} subtests)',
                     'ids': json.dumps(ids, ensure_ascii=False)})

    for node in tree.body:
        if not _has_refs(node):
            continue
        if isinstance(node, ast.ClassDef):
            w = f'{rel}:{node.lineno}: class {node.name}'
            if len(node.bases) != 1 or ast.unparse(node.bases[0]) not in ('unittest.TestCase', 'TestCase') \
                    or node.keywords:
                raise NotDerivable(f'{w} has subtests but its base is not exactly unittest.TestCase (inheritance and '
                                   'mixins are not counted)')
            if node.name in bases or names[node.name] > 1 or defined[node.name] > 1:
                raise NotDerivable(f'{w} has subtests and is the base of another class (or is defined twice)')
            if not all(skip_deco(d) for d in node.decorator_list):
                raise NotDerivable(f'{w}: a decorator other than unittest.skip / skipIf / skipUnless')
            meths = Counter(m.name for m in node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)))
            for m in node.body:     # BETA3-RB-09: a class-body alias (test_y = test_x) runs the same subtests again
                tg = m.targets if isinstance(m, ast.Assign) else [m.target] if isinstance(m, (ast.AnnAssign,
                                                                                            ast.AugAssign)) else []
                if any(isinstance(t, ast.Name) and (t.id.startswith('test') or t.id in meths) for t in tg) or \
                        isinstance(getattr(m, 'value', None), ast.Name) and m.value.id in meths:
                    raise NotDerivable(f'{rel}:{m.lineno}: {node.name}: a class-body assignment names a test method '
                                       '(alias or rebinding): the collected tests are not the source definitions')
            for m in node.body:
                if not _has_refs(m):
                    continue
                wm = f'{rel}:{m.lineno}: {node.name}.{getattr(m, "name", "?")}'
                if not isinstance(m, ast.FunctionDef) or not m.name.startswith('test') or meths[m.name] > 1:
                    raise NotDerivable(f'{wm}: subtests outside a single synchronous test method (helper, alias, async '
                                       'or nested class)')
                if not all(skip_deco(d) for d in m.decorator_list):
                    raise NotDerivable(f'{wm}: decorator(s) {[_call_name(d) for d in m.decorator_list]} on a test with '
                                       'subtests (expectedFailure / parametrize are not modelled outcome shapes)')
                emit(m, [node.name], False)
        elif isinstance(node, ast.FunctionDef) and node.name.startswith('test') and not node.decorator_list \
                and [a.arg for a in node.args.args] == ['subtests'] and not node.args.kwonlyargs \
                and not node.args.vararg and not node.args.kwarg:
            if defined[node.name] > 1:      # BETA3-RB-09: only the last definition is collected
                raise NotDerivable(f'{rel}:{node.lineno}: test function {node.name!r} is defined more than once')
            emit(node, [], True)
        else:
            raise NotDerivable(f'{rel}:{node.lineno}: subtests in {type(node).__name__} {getattr(node, "name", "")!r} '
                               '(not a counted test: decorated, fixture under another name, or module-level code)')
    stray = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr in ('subTest', 'test')
             and (n.attr == 'subTest' or isinstance(n.value, ast.Name) and n.value.id == 'subtests') and id(n) not in used]
    if stray:
        raise NotDerivable(f'{rel}:{stray[0].lineno}: a subtest reference that is not a counted `with` item (alias, '
                           'receiver other than self, call outside a with statement)')
    return rows


def derive(tests_dir: Path, prefix: str = 'qa/ata_adapter/tests/') -> list[dict]:
    tests_dir = Path(tests_dir)
    if not tests_dir.is_dir():
        raise NotDerivable(f'{tests_dir}: the tests folder does not exist')
    rows = []
    for f in sorted(tests_dir.rglob('*.py')):
        rel = f.relative_to(tests_dir).as_posix()
        tree = _parse(f, rel)
        if not _collected(rel):
            ref = next(_refs(tree), None)
            if ref is not None:
                raise NotDerivable(f'{rel}:{ref.lineno}: subtests in a module pytest does not collect by default '
                                   '(helper module or a norecursedirs folder): not counted exactly')
            continue
        rows += _module(tree, rel, prefix)
    return rows


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    prefix = 'qa/ata_adapter/tests/'
    if '--prefix' in argv:
        i = argv.index('--prefix')
        prefix = argv[i + 1]
        del argv[i:i + 2]
    if len(argv) != 2:
        print(__doc__.split('\n')[3].strip())
        return 64
    try:
        rows = derive(Path(argv[0]), prefix)
    except NotDerivable as e:
        print(f'subtest declaration NOT DERIVABLE: {e}')
        return 2
    with open(argv[1], 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, ['node_id', 'count', 'evidence', 'ids'])
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f"{r['node_id']},{r['count']}")
    print(f'subtest declaration: {len(rows)} parent(s), {sum(int(r["count"]) for r in rows)} subtests')
    return 0


if __name__ == '__main__':
    sys.exit(main())
