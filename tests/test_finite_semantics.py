"""Mathematical checks for main.pdf. Each set is a single complete valuation."""
import pytest

from nl2dltl_harness.semantics import evaluate_global as glob, evaluate_local as local
from nl2dltl_harness.validation import FormulaError


def test_domain_and_window_edges():
    trace = [set(), {'p'}, {'p'}, {'p'}]
    assert local('<p,2>', trace, (1, 3))
    assert not local('<p,2>', trace, (1, 3), 2)
    assert local('<p,2>', trace, (1, 4), 2)
    assert not local('<q,1>', trace)
    assert local('True', [set()])
    for interval in [(1, 1), (-1, 2), (1, 5), (1, 2.5)]:
        with pytest.raises(ValueError):
            local('True', trace, interval)
    for position in (0, 3, True):
        with pytest.raises(ValueError):
            local('True', trace, (1, 3), position)
    with pytest.raises(ValueError):
        local('True', [])
    with pytest.raises(FormulaError):
        local('<q,1>', trace, atoms={'p'})


def test_remark_one():
    trace = [{'p'}, {'p', 'q'}, {'p'}]
    assert local('(<p,3> U <q,1>)', trace)
    assert not local('(<p,3> U <q,1>)', trace, (0, 2))
    assert local('(<p,3> U <q,1>)', [{'q'}])
    assert not local('(<p,1> U <q,1>)', [{'p'}])
    assert local('not <p,2>', trace, position=2)
    assert not local('<not p,2>', trace, position=2)
    assert local('not (True U not <p,1>)', trace)
    assert not local('not (True U not <p,2>)', trace)


def test_interval_composition():
    f = {'a': '(True U <p,1>)', 'b': '(True U <q,1>)', 'c': '<p,2>'}
    assert glob('(a AND b)', f, [{'q'}, {'p'}])
    assert not glob('(a CHOP b)', f, [{'q'}, {'p'}])
    assert not glob('(a CHOP b)', f, [{'p', 'q'}])
    assert not glob('(c CHOP b)', f, [{'p'}, {'p','q'}])
    assert glob('(a CHOP a)', f, [{'p'}, {'p'}])
    assert not glob('(a CHOP a)', f, [{'p'}])
    inv = {'a': 'not (True U not <p,1>)', 'b': 'not (True U not <q,1>)'}
    assert glob('(a CHOP b)', inv, [{'p'}, {'q'}, {'q'}])
    assert not glob('a', inv, [{'p'}, {'q'}])


def test_fig_one_equation_four_and_example_four():
    marks = {'a': {1, 2, 9, 10, 14, 15}, 'b': {4, 5, 10, 11, 13, 14},
             'c': {2, 3, 4}, 'd': {5, 6}, 'e': {7, 8}}
    trace = [{p for p, positions in marks.items() if t in positions} for t in range(16)]
    formulas = {
        'x': '((True U <a,2>) AND (True U <b,2>))',
        'y': 'not (not (not <b,1> U <c,3>) AND not (True U <c,5>))',
        'z': '(True U (<d,2> AND (True U <(e AND not d),2>)))',
    }
    expression = '((x AND (y CHOP z)) CHOP (x CHOP x))'
    assert glob(expression, formulas, trace)
    for key, interval in [('x',(0,9)), ('x',(9,13)), ('x',(13,16)), ('y',(0,5)), ('z',(5,9))]:
        assert local(formulas[key], trace, interval)
    for p, start in [('a', 1), ('b', 4)]:
        assert [t for t in range(9) if local(f'<{p},2>', trace, (0,9), t)] == [start]
    trace[8].remove('e')
    assert not glob(expression, formulas, trace)
