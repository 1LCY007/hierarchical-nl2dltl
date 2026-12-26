"""Finite-trace and protocol checks. No LLM or scene needed."""
from itertools import product

import pytest

from hierarchy.composer import compose
from nl2dltl_harness.semantics import evaluate_block, evaluate_global
from nl2dltl_harness.validation import Parser, validate


def edge(a, b, kind='finish_to_start'):
    return dict(predecessor=a, successor=b, type=kind,
                evidence='request', basis='explicit', reason='test constraint')


def block(bid, ids, fs=(), ss=(), duration=1):
    atoms = {p: dict(proposition_id=p, skill='clean', object=p, location='room') for p in ids}
    rows = [dict(proposition_id=p, duration_steps=duration, estimated_execution_time_s=duration,
                 source='prior_estimation') for p in ids]
    relations = [dict(type=kind, predecessor=a, successor=b)
                 for kind, edges in [('finish_to_start', fs), ('start_to_start', ss)]
                 for a, b in edges]
    formula = f'(True U <{ids[0]},{duration}>)'
    for p in ids[1:]:
        op = 'CHOP' if fs else 'AND'
        formula = f'({formula} {op} (True U <{p},{duration}>))'
    return dict(status='complete', block_id=bid, atoms=atoms, relations=relations, formula=formula,
                duration_assumptions=dict(step_seconds=1, durative_propositions=rows))


def report(*entries, fs=(), ss=()):
    return dict(instruction='request', status='local_complete', unresolved=[], possible_duplicate_actions=[],
                task_blocks=[dict(block_id=e['block_id']) for e in entries], local_results=list(entries),
                global_dependencies=[edge(a, b) for a, b in fs] + [edge(a, b, 'start_to_start') for a, b in ss])


def compiled(r):
    result = compose(r)
    assert result['status'] == 'composed', result
    spec = result['specification']
    assert validate(spec)['valid']
    assert not result['validation']['semantic_verified']
    phi, psi = spec['global_formula'], spec['local_fragments']
    d = spec['complete_specification']
    by_id = {row['block_id']: row['formula'] for row in r['local_results']}
    assert d['Psi'] == psi == {f'psi_{i}': by_id[b['block_id']] for i, b in enumerate(r['task_blocks'], 1)}
    assert set(d) == {'phi', 'Psi'}
    assert 'dependency_guards' not in result
    names = psi
    assert Parser(phi, {}, names).parse('global') == result['global_tree']
    return lambda trace: evaluate_global(phi, names, list(map(set, trace)))


def test_internal_chop_and_ss_keep_original_scope():
    entry = block('my block', 'abc', fs=['ab'], ss=['ac'])
    entry['formula'] = ('((((True U <a,1>) CHOP (True U <b,1>)) AND (True U <c,1>))'
                        ' AND (not <c,1> U (<a,1> AND (True U <c,1>))))')
    r = report(entry)
    result = compose(r)
    assert result['status'] == 'composed', result
    check = compiled(r)
    for trace in product(['', 'a', 'b', 'c', 'ac', 'bc'], repeat=3):
        assert check(trace) == evaluate_block(entry['formula'], list(map(set, trace)))
    assert check(['a', 'b', 'c'])
    assert not check(['c', 'a', 'b'])


@pytest.mark.parametrize('relation', ['none', 'fs'])
def test_global_windows(relation):
    opts = {} if relation == 'none' else {relation: ['AB']}
    r = report(block('A', 'a', duration=2), block('B', 'b'), **opts)
    check = compiled(r)
    op = 'CHOP' if relation == 'fs' else 'AND'
    assert compose(r)['specification']['global_formula'] == f'(psi_1 {op} psi_2)'
    for length in range(1, 6):
        for trace in product(['', 'a', 'b', 'ab'], repeat=length):
            ends = [i for i in range(1, length) if 'a' in trace[i-1] and 'a' in trace[i]]
            starts = [i for i, row in enumerate(trace) if 'b' in row]
            # CHOP splits satisfaction intervals. It does not police repeated activity.
            expected = any(relation == 'none' or i < j for i in ends for j in starts)
            assert check(trace) == expected, trace


@pytest.mark.parametrize('fs,ss,reason', [
    ([], ['AB'], 'cross_block_ss'),
    (['BC'], ['AB'], 'cross_block_ss'),
    (['AC', 'BC', 'BD'], [], 'non_series_parallel_fs'),
])
def test_unrepresentable_dependencies_keep_graph_and_blocks(fs, ss, reason):
    r = report(block('A', 'ax'), block('B', 'by'), block('C', 'c'), block('D', 'd'), ss=ss, fs=fs)
    r['local_results'].reverse()
    result = compose(r)
    assert result['status'] == 'needs_review'
    assert result['review_reasons'] == [reason]
    assert result['global_dependencies'] == r['global_dependencies']
    assert result['local_fragments']['psi_1'] == r['local_results'][-1]['formula']
    assert not {'candidate', 'specification', 'dependency_guards', 'global_tree'} & result.keys()


def test_no_extra_precedence():
    fs = ['AB', 'AC', 'BD', 'CD', 'AD']
    r = report(*(block(p.upper(), p) for p in 'abcd'), fs=fs)
    assert compose(r)['strategy'] == 'series_parallel'
    check = compiled(r)
    for times in product(range(4), repeat=4):
        starts = dict(zip('ABCD', times))
        trace = [{p.lower() for p, s in starts.items() if s == t} for t in range(4)]
        assert check(trace) == all(starts[a] < starts[b] for a, b in fs)


def test_review_gating():
    r = report(block('A', 'a'))
    r['unresolved'] = [dict(evidence='request', reason='unsupported synchrony')]
    result = compose(r)
    assert result['status'] == 'needs_review' and 'specification' not in result
    assert result['candidate']['phi'] == 'psi_1'
    r.update(unresolved=[], possible_duplicate_actions=[dict(blocks=['A', 'B'])])
    assert compose(r)['status'] == 'needs_review'
    r = report(block('A', 'a'), block('B', 'b'))
    r['local_results'][1]['atoms']['b']['object'] = 'a'
    assert compose(r)['review_reasons'] == ['possible_duplicate_actions']


@pytest.mark.parametrize('bad', [
    lambda r: r['local_results'].pop(),
    lambda r: r['local_results'][1].update(block_id='A'),
    lambda r: r['local_results'][0].update(status='needs_review'),
    lambda r: r['local_results'][0].update(formula='True'),
    lambda r: r['local_results'][0].update(local_tree={}),
    lambda r: r['local_results'][0].update(formula='(True U <a,5>)'),
    lambda r: r['local_results'][1].update(block('B', 'a')),
    lambda r: r['local_results'][0]['duration_assumptions'].update(step_seconds=2),
    lambda r: r['local_results'][0]['duration_assumptions']['durative_propositions'][0].update(duration_steps=9),
    lambda r: r['task_blocks'][1].update(depends_on=[]),
    lambda r: r.update(global_dependencies={}),
    lambda r: r['global_dependencies'].append(edge('B', 'A', 'start_to_start')),
    lambda r: r['global_dependencies'].append(edge('A', 'B')),
    lambda r: r['global_dependencies'][0].update(successor='X'),
    lambda r: r['global_dependencies'][0].update(type='overlap'),
    lambda r: r['global_dependencies'][0].update(evidence='made up'),
    lambda r: r['global_dependencies'][0].update(successor_action='b'),
])
def test_bad_report_cannot_be_promoted(bad):
    r = report(block('A', 'a'), block('B', 'b'), fs=['AB'])
    bad(r)
    result = compose(r)
    assert result['status'] == 'blocked' and 'specification' not in result and 'candidate' not in result


def test_one_psi_per_block_with_internal_and_external_chop():
    r = report(block('A', 'ab', fs=['ab']), block('B', 'cd', fs=['cd']), fs=['AB'])
    d = compose(r)['specification']['complete_specification']
    assert d['phi'] == '(psi_1 CHOP psi_2)'
    assert set(d) == {'phi', 'Psi'}
    assert all('CHOP' in expr for expr in d['Psi'].values())
    check = compiled(r)
    assert check(['a', 'b', 'c', 'd'])
    assert not check(['b', 'a', 'c', 'd'])
    assert not check(['a', 'c', 'b', 'd'])


@pytest.mark.parametrize('name', ['edge1', 'edge_1', 'EDGE_2'])
def test_reject_synthetic_operands(name):
    spec = compose(report(block('A', 'a')))['specification']
    d = spec['complete_specification']
    d['phi'] = spec['global_formula'] = f'(psi_1 AND {name})'
    d['guards'] = {name: 'True'}
    assert not validate(spec)['valid']
    del d['guards']
    d['Psi'][name] = 'True'
    assert not validate(spec)['valid']
