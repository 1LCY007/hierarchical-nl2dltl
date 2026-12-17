"""Independent finite-trace checks for the existing explicit syntax (paper §2.1.2)."""
import re

from .validation import Parser, RESERVED, FormulaError


def _bounds(trace, interval):
    if not trace or any(not isinstance(v, (set, frozenset)) for v in trace):
        raise ValueError('Expected a nonempty sequence of proposition sets')
    s, e = (0, len(trace)) if interval is None else interval
    if type(s) is not int or type(e) is not int or not 0 <= s < e <= len(trace):
        raise ValueError('Expected a nonempty half-open interval within the trace')
    return s, e


def _local_tree(formula, trace, atoms):
    # Absent propositions may be false everywhere. Supply atoms to enforce a vocabulary.
    if atoms is None:
        atoms = set(re.findall(r'[A-Za-z_][A-Za-z_0-9]*', formula)) - RESERVED
    elif any(not v.issubset(atoms) for v in trace):
        raise ValueError('Valuation outside the declared vocabulary')
    return Parser(formula, atoms, {}).parse('local')


def _holds(node, trace, t, end):
    op = node['op']
    if op == 'True':
        return True
    if op == 'ref':
        return node['name'] in trace[t]
    if op == 'hold':
        stop = t + node['duration']
        return stop <= end and all(_holds(node['state'], trace, k, end) for k in range(t, stop))
    args = node['args']
    if op == 'not':
        return not _holds(args[0], trace, t, end)
    left, right = args
    if op == 'AND':
        return _holds(left, trace, t, end) and _holds(right, trace, t, end)
    if op == 'OR':
        return _holds(left, trace, t, end) or _holds(right, trace, t, end)
    if op == 'U':
        for i in range(t, end):
            if _holds(right, trace, i, end):
                return True
            if not _holds(left, trace, i, end):
                break
        return False
    raise FormulaError(op)


def evaluate_local(formula, trace, interval=None, position=None, *, atoms=None):
    """Use absolute indices. Default to the interval start."""
    s, e = _bounds(trace, interval)
    t = s if position is None else position
    if type(t) is not int or not s <= t < e:
        raise ValueError('Position outside interval')
    return _holds(_local_tree(formula, trace, atoms), trace, t, e)


def evaluate_global(formula, local_formulas, trace, interval=None, *, atoms=None):
    """Interpret the supplied expression directly over small finite traces."""
    start, end = _bounds(trace, interval)
    fragments = {name: _local_tree(expr, trace, atoms) for name, expr in local_formulas.items()}
    root = Parser(formula, {}, fragments).parse('global')

    def visit(node, s, e):
        if node['op'] == 'ref':
            return _holds(fragments[node['name']], trace, s, e)
        left, right = node['args']
        if node['op'] == 'AND':
            return visit(left, s, e) and visit(right, s, e)
        if node['op'] == 'CHOP':
            return any(visit(left, s, b) and visit(right, b, e) for b in range(s + 1, e))
        raise FormulaError(node['op'])

    return visit(root, start, end)
