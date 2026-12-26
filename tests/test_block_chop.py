import pytest

from hierarchy.structured_manager import parse_plan
from nl2dltl_harness.group_contract import Issue, validate_formula
from nl2dltl_harness.semantics import evaluate_block, evaluate_global, evaluate_local
from nl2dltl_harness.validation import FormulaError


def compose(ids, fs, ss=()):
    relations = [dict(type=kind, predecessor=a, successor=b)
                 for kind, edges in [('finish_to_start', fs), ('start_to_start', ss)]
                 for a, b in edges]
    actions = dict(actions=[dict(proposition_id=p) for p in ids], relations=relations)
    durations = dict(durative_propositions=[dict(proposition_id=p, duration_steps=1) for p in ids])
    leaves = {p: f'(True U <{p},1>)' for p in ids}
    constraints = [f'(not <{b},1> U (<{a},1> AND {leaves[b]}))' for a, b in ss]
    result = validate_formula(dict(local_fragments=leaves, ss_constraints=constraints), actions, durations)
    return result['local_formula']


def test_single_goal_with_internal_sequence():
    task = 'Retrieve a book then place it on a shelf.'
    plan = dict(task_blocks=[dict(block_id='B1', description=task)],
                global_dependencies=[], unresolved=[])
    assert len(parse_plan(plan, task, set())) == 1
    formula = compose('ba', ['ab'])
    assert formula == '((True U <a,1>) CHOP (True U <b,1>))'
    assert evaluate_block(formula, [{'a'}, {'b'}])
    assert not evaluate_block(formula, [{'a', 'b'}])
    assert not evaluate_block(formula, [{'b'}, {'a'}])
    with pytest.raises(FormulaError):
        evaluate_local(formula, [{'a'}, {'b'}])
    with pytest.raises(FormulaError):
        evaluate_block(f'(True U {formula})', [{'a'}, {'b'}])


def test_branching_and_independent_action():
    formula = compose('dcba', ['ab', 'ac'])
    for trace in [[{'d'}, {'a'}, {'b','c'}], [{'a'}, {'c'}, {'b'}, {'d'}]]:
        assert evaluate_block(formula, trace)
    assert not evaluate_block(formula, [{'d', 'b'}, {'a'}, {'c'}])


def test_coffee_and_ss_scope():
    formula = compose('abcdef', ['ab','bd','cd','de','ef'])
    leaves = {p: f'(True U <{p},1>)' for p in 'abcdef'}
    for trace in [[{'c'}, {'a'}, {'b'}, {'d'}, {'e'}, {'f'}],
                  [{'a'}, {'b'}, {'d'}, {'c'}, {'e'}, {'f'}]]:
        assert evaluate_block(formula, trace) == evaluate_global(
            '((((a CHOP b) AND c) CHOP d) CHOP (e CHOP f))', leaves, trace)
    mixed = compose('abcd', ['ab'], ['ac'])
    assert evaluate_block(mixed, [{'d'}, {'a','c'}, {'b'}])
    assert evaluate_block(mixed, [{'a'}, {'b'}, {'c','d'}])
    assert not evaluate_block(mixed, [{'c'}, {'a'}, {'b','d'}])


def test_unrepresentable_without_sharing():
    with pytest.raises(Issue, match='without extra ordering'):
        compose('abcd', ['ac','bc','bd'])
