import json

import pytest

from nl2dltl_harness.agent import run_agent
from nl2dltl_harness.context import ROOT
from nl2dltl_harness.llm import Config
from nl2dltl_harness.tools import ToolBox, SECTIONS, MAX_RESULT, encode


def tool(key, name, **args):
    return dict(id=key, type='function', function=dict(name=name, arguments=encode(args)))


def batch(*calls):
    return dict(calls=list(calls), finish='tool_calls', content=None, input_tokens=5, output_tokens=3)


answer = (ROOT / 'examples/offline_response.json').read_text(encoding='utf8')
final = dict(calls=[], content=answer, finish='stop', input_tokens=10, output_tokens=2)


class Script:
    def __init__(self, *steps):
        self.steps = iter(steps)
        self.requests = []

    def step(self, history, tools):
        self.requests.append((history.copy(), tools))
        return next(self.steps)


def test_iterative(tmp_path):
    client = Script(batch(tool('a', 'read_manual', section='until'),
                          tool('b', 'search_knowledge', query='duration')),
                    batch(tool('c', 'validate_formula', specification=json.loads(answer))), final)
    r, path = run_agent('hold', Config(), tmp_path, adapter=client, max_steps=3)
    assert r['status'] == 'complete' and not r['validation']['semantic_verified']
    assert r['input_tokens'] == 20 and r['output_tokens'] == 8
    assert r['api_calls'] == r['tool_invocations'] == 3
    assert json.loads(path.read_text()) == r
    history, schemas = client.requests[-1]
    assert len(client.requests[0][1]) == 5 and not schemas and history[1]['content'] == 'hold'
    assert 'NL2dLTL agent' in history[0]['content'] and 'Core Manual for NL2dLTL' in history[0]['content']
    assert [m['tool_call_id'] for m in history if m['role'] == 'tool'] == ['a', 'b', 'c']
    assert json.loads(history[-1]['content'])['valid']


def test_controls(tmp_path):
    call = tool('a', 'search_memory', query='p')
    for client, opts, expected in [
        (Script(final), {}, 'complete'),
        (Script(batch(call)), {'max_steps': 1}, 'step_limit'),
        (Script(batch(call, call)), {}, 'invalid_call_id'),
        (Script(), {'context_bytes': 1}, 'context_limit'),
        (Script(dict(final, content='invalid')), {}, 'invalid'),
        (Script(dict(final, finish='length')), {}, 'unexpected_stop'),
    ]:
        r, _ = run_agent('x', Config(), tmp_path, adapter=client, **opts)
        assert r['reason'] == expected
        if expected == 'step_limit':
            assert not r['tool_invocations']
    r, _ = run_agent('x', Config(), tmp_path, adapter=Script(batch(call), final))
    assert r['rejected_calls'] == 1 and not r['tool_invocations']
    r, _ = run_agent('x', Config(), tmp_path, adapter=Script(batch(call), final), memory=True)
    assert r['tool_invocations'] == 1


def test_timeout(tmp_path):
    class Timeout:
        def step(self, history, tools):
            raise TimeoutError('secret')
    r, path = run_agent('secret', Config(api_key='secret'), tmp_path, adapter=Timeout())
    assert r['api_calls'] == 1 and r['reason'] == 'TimeoutError'
    assert r['usage_partial'] and 'secret' not in path.read_text()


def test_placeholder_is_preserved_for_review(tmp_path):
    spec = json.loads(answer)
    spec['local_fragments']['psi_1'] = 'True'
    spec['complete_specification']['Psi'] = spec['local_fragments']
    r, _ = run_agent('Clean the cup', Config(), tmp_path, adapter=Script(dict(final, content=encode(spec))))
    assert r['status'] == 'needs_review' and r['validation']['valid']
    assert r['validation']['review_fragments'] == ['psi_1']
    assert r['parsed_output'] == spec


def test_one_step_review_for_draft_and_final(tmp_path):
    spec = json.loads(answer)
    spec['local_fragments']['psi_1'] = '<p,1>'
    spec['complete_specification']['Psi'] = spec['local_fragments']
    spec['duration_assumptions'] = {'unknown': 'execution time unknown'}
    draft = batch(tool('check', 'validate_formula', specification=spec))
    r, _ = run_agent('Wash a cup', Config(), tmp_path,
                     adapter=Script(draft, dict(final, content=encode(spec))))
    assert r['status'] == 'needs_review' and r['validation']['valid']
    assert r['validation']['duration_issues'] == json.loads(r['messages'][-2]['content'])['duration_issues']
    assert r['parsed_output'] == spec
    for clause in ('Hold p for one step', 'Hold p for 1 execution step', '保持 p 一步'):
        spec['duration_assumptions'] = {'hold_evidence': {'p': clause}}
        assert not ToolBox(instruction=clause).check(spec)['duration_issues']
        assert ToolBox(instruction='Wash a cup').check(spec)['duration_issues']


@pytest.mark.parametrize('cost', [{}, {'skill_cost': {}}, {'skill_cost': {'clean': 4}}])
def test_scene_references_and_action_estimates(tmp_path, cost):
    scene = dict(robots=[{'skills': {'clean': 1.0}}], ground_truth='hidden',
                 goal_state='hidden', intent_truth='hidden', environment={'objects': ['cup', 'pan']}, **cost)
    spec = json.loads(answer)
    actions = [
        dict(atom='cleaning_cup', skill='clean', object='cup', source='estimated', value=3, unit='s',
             basis='Small cup with a light stain'),
        dict(atom='cleaning_pan', skill='clean', object='pan', source='estimated', value=12, unit='s',
             basis='Large pan with burned residue'),
    ]
    spec['duration_assumptions'] = {'actions': actions}
    spec['atomic_propositions'] = {'cleaning_cup': 'Cleaning cup', 'cleaning_pan': 'Cleaning pan'}
    spec['local_fragments'] = {'cup': '(True U <cleaning_cup,3>)', 'pan': '(True U <cleaning_pan,12>)'}
    spec['global_formula'] = '(cup AND pan)'
    spec['complete_specification'] = dict(phi=spec['global_formula'], Psi=spec['local_fragments'])
    r, _ = run_agent('Clean the cup and pan', Config(), tmp_path, scene=scene,
                     adapter=Script(dict(final, content=encode(spec))))
    assert r['status'] == 'complete'
    data = json.loads(r['messages'][1]['content'].split('\n', 1)[1])
    assert data == dict(robots=scene['robots'], environment=scene['environment'], **cost)
    assert r['parsed_output']['duration_assumptions']['actions'] == actions
    box = ToolBox(scene=scene)
    for update in (dict(skill='clean and drop'), dict(source='skill_cost'),
                   dict(source='unknown', value=1), dict(value=1, basis='default skill level')):
        spec['duration_assumptions']['actions'] = [dict(actions[0], **update)]
        assert box.check(spec)['duration_issues']
    spec['duration_assumptions']['actions'] = [dict(actions[0], source='unknown',
                                                    value=None, unit=None, basis='No evidence')]
    assert box.check(spec)['duration_issues']


@pytest.mark.parametrize('value,formula,expected', [
    (45, '(True U <cleaning_pan,45>)', 'complete'),
    (1, '<cleaning_pan,1>', 'complete'),
    (45, '<cleaning_pan,1>', 'needs_review'),
    (45, '<cleaning_pan,4>', 'needs_review'),
    (45, '<pan_clean,45>', 'needs_review'),
    (45, 'True', 'needs_review'),
    (45.5, '<cleaning_pan,45>', 'needs_review'),
    (45, '(<cleaning_pan,45> AND <cleaning_pan,4>)', 'needs_review'),
])
def test_action_duration_mapping(tmp_path, value, formula, expected):
    spec = json.loads(answer)
    spec['atomic_propositions'] = {'cleaning_pan': 'Cleaning pan', 'pan_clean': 'Pan is clean'}
    row = dict(atom='cleaning_pan', skill='clean', object='pan', source='estimated',
               value=value, unit='seconds', basis='Grease on this pan requires scrubbing')
    spec['duration_assumptions'] = {'actions': [row]}
    spec['local_fragments'] = {'psi_1': formula, 'unused': '<cleaning_pan,45>'}
    spec['complete_specification']['Psi'] = spec['local_fragments']
    draft = batch(tool('check', 'validate_formula', specification=spec))
    record, _ = run_agent('Clean the pan', Config(), tmp_path,
                          adapter=Script(draft, dict(final, content=encode(spec))))
    assert record['status'] == expected
    issues = record['validation']['duration_issues']
    assert bool(issues) == (expected == 'needs_review')
    assert issues == json.loads(record['messages'][-2]['content'])['duration_issues']


def test_read():
    box = ToolBox()
    for section in SECTIONS:
        result = box.dispatch('a', 'read_manual', encode(dict(section=section)))
        assert result['items'] and len(encode(result)) <= MAX_RESULT
        assert all(i['version'] for i in result['items'])
    assert box.dispatch('x', 'search_knowledge', '{"query":"Chop"}')['items']
    assert box.dispatch('x', 'search_memory', '{}')['code'] == 'disabled_tool'
    assert box.dispatch('x', 'read_manual', '{"section":"../"}')['code'] == 'unknown_section'
    for args in ('[1]', '{', '{"query":""}', '{"query":"p","limit":true}', '{"query":"a","path":"b"}'):
        assert box.dispatch('x', 'search_knowledge', args)['code'] == 'bad_arguments'
    draft = json.loads(answer)
    draft['local_fragments']['psi_1'] = '<p,0>'
    result = box.dispatch('x', 'validate_formula', encode(dict(specification=draft)))
    assert not result['valid'] and result['errors'][0]['field'] == 'local_fragments.psi_1'


def test_trusted_sources(tmp_path):
    kb = tmp_path / 'knowledge_base'
    for name in ('duration', 'examples', 'memory'):
        (kb / name).mkdir(parents=True)
    box = ToolBox(True, tmp_path)
    row = dict(id='a', content='washing', reviewer='R', date='D', source_run='S',
               validation_status='human_approved')
    cases = [row, dict(row, id='b', validation_status='formally_validated'),
             dict(row, id='c', validation_status='pending'), dict(row, id='d', reviewer='')]
    (kb / 'memory/approved_cases.jsonl').write_text('\n'.join(map(encode, cases)))
    (kb / 'memory/correction_rules.md').write_text('```json\n' + encode(dict(row, id='rule')) + '\n```')
    result = box.dispatch('x', 'search_memory', '{"query":"washing"}')
    assert {i['id'] for i in result['items']} == {'a', 'rule'}
    ex = json.loads((ROOT / 'examples/library.json').read_text(encoding='utf8'))[0]
    (kb / 'examples/approved_examples.jsonl').write_text(encode(ex) + '\n' + encode(
        dict(ex, id='approved', validation_status='human_approved', provenance='review')))
    assert [i['id'] for i in box.dispatch('x', 'search_examples', '{"query":"hold"}')['items']] == ['approved']
    pair = dict(action='wash', object='cup')
    data = [dict(pair, value=3, unit='s', source='test', origin='estimated', id='w')]
    (kb / 'duration/duration_database.json').write_text(encode(data))
    assert box.dispatch('x', 'lookup_duration', encode(pair))['items'][0]['payload']['value'] == 3
    assert not box.dispatch('x', 'lookup_duration', encode(dict(pair, object='table')))['items']
