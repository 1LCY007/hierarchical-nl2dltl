"""Run from repository root via python -m pytest -s tests/check_relation_semantics.py."""
from itertools import product

from nl2dltl_harness.semantics import evaluate_global, evaluate_local


def evaluate(trace, da, db):
    a, b = f'<a,{da}>', f'<b,{db}>'
    fa, fb = f'(True U {a})', f'(True U {b})'
    independent = evaluate_local(f'({fa} AND {fb})', trace)
    ss = evaluate_local(f'(not <b,1> U ({a} AND {fb}))', trace)
    chop = evaluate_global('(left CHOP right)', {'left': fa, 'right': fb}, trace)
    return independent, ss, chop


def test_windows():
    total = contiguous = 0
    for n in range(1, 6):
        for trace in product((set(), {'a'}, {'b'}, {'a', 'b'}), repeat=n):
            sa = [t for t in range(n) if 'a' in trace[t]]
            sb = [t for t in range(n) if 'b' in trace[t]]
            for da, db in product(range(1, 4), repeat=2):
                wa = [i for i in sa if all(t in sa for t in range(i, i + da))]
                wb = [i for i in sb if all(t in sb for t in range(i, i + db))]
                both = bool(wa and wb)
                result = evaluate(trace, da, db)
                assert result == (both, both and wa[0] <= sb[0], both and wa[0]+da <= wb[-1])
                total += 1
                if (both and sa[-1]-sa[0]+1 == len(sa) and sb[-1]-sb[0]+1 == len(sb)):
                    assert result[1] == (sa[0] <= sb[0])
                    if len(sa) == da and len(sb) == db:
                        assert result[2] == (sa[-1]+1 <= sb[0])
                    contiguous += 1
    print('trace/duration combinations', total, 'single valid intervals', contiguous)


def test_boundaries():
    a, b, ab, gap = {'a'}, {'b'}, {'a','b'}, set()
    for trace, expected in [
        ([ab, a], (True, True, False)),
        ([a, ab], (True, True, False)),
        ([a, a, b], (True, True, True)),
        ([a, a, gap, b], (True, True, True)),
        ([b, a, a], (True, False, False)),
        ([a, b], (False, False, False)),
        ([a, a], (False, False, False)),
        ([a, a, ab], (True, True, True)),  # A actually continues past cut
        ([b, a, a, b], (True, False, True)),  # earlier B outside its fragment
        ([a, b, a, a], (True, False, False)),  # initial A too short
    ]:
        assert evaluate(trace, 2, 1) == expected
    assert evaluate([a, b, a, a, b], 2, 1) == (True, False, True)
    assert evaluate([b, a, ab, b], 2, 2) == (True, False, False)



def test_current_examples_and_rules():
    import json
    from nl2dltl_harness.group_contract import RELATIONS, validate_formula
    from nl2dltl_harness.tools import ToolBox

    box = ToolBox()
    for name in RELATIONS:
        reply = box.dispatch(name, 'read_manual', json.dumps({'section': name}))
        item, = reply['items']
        assert item['id'] == name and item['payload'].strip()
        print(name, item['source'], item['version'][:12])
    # Preserve all seven original duration vectors without loading task examples.
    for steps in [(30,), (45,), (30, 45), (2,), (9,), (18,), (30, 18)]:
        holds = [dict(proposition_id=f'p{i}', duration_steps=d) for i, d in enumerate(steps, 1)]
        row = dict(actions=holds, relations=[], durative_propositions=holds)
        local = f'(True U <p1,{steps[0]}>)'
        if len(steps) == 2:
            local = f'({local} AND (True U <p2,{steps[1]}>))'
        validate_formula(dict(local_formula=local), row, row)
        trace = [set()]
        for hold in reversed(holds):
            trace.extend([{hold['proposition_id']}] * hold['duration_steps'])
        assert evaluate_local(local, trace)
        assert not evaluate_local(local, trace[:-1])
