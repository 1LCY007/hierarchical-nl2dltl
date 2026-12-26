"""Real provider only. Running these tests incurs API charges."""
from pathlib import Path
import json

import pytest
import yaml

from hierarchy.__main__ import DEFAULT_SCENE, provider
from hierarchy.pipeline import translate
from hierarchy.task_blocks import TaskBlock
from nl2dltl_harness.group_contract import Issue, validate_formula
from nl2dltl_harness.structured import Limits, run_structured

API = Path('llm_client/api_deepseek-flash_think.yaml')
pytestmark = pytest.mark.skipif(not API.exists(), reason='Local DeepSeek Flash file required')
OUTPUT = Path('runs/live')


@pytest.fixture
def inputs():
    api = yaml.safe_load(API.read_text(encoding='utf-8-sig'))
    return yaml.safe_load(DEFAULT_SCENE.read_text(encoding='utf8')), provider(api['manager']), provider(api['group'])


def test_explicit(inputs):
    scene, manager, group = inputs
    report, path = translate('Clean the living room sofa for 3.2 seconds.', scene, manager,
                             OUTPUT, limits=Limits(), step_seconds=.5, group_config=group)
    print(path)
    assert report['status'] == 'local_complete'
    entry, = report['local_results']
    row, = entry['duration_assumptions']['durative_propositions']
    assert (row['source'], row['duration_steps']) == ('user', 7)
    log = (path.parent / entry['trace']).read_text(encoding='utf8')
    assert group.api_key not in log and group.endpoint not in log
    assert json.loads(log)['api_calls'] >= 3


def test_directed_recovery(inputs):
    scene, _, group = inputs
    task = 'Clean the kitchen shelf.'
    faults = ['invalid_duration', 'missing_action', 'invalid_syntax']

    def review(stage, context, result):
        if stage == 3 and faults:
            fault = faults.pop(0)
            if fault == 'invalid_syntax':
                draft = dict(local_formula=result['local_formula'] + ')')
                validate_formula(draft, *context['stages'])
                pytest.fail('Parser accepted an unmatched parenthesis')
            raise Issue(fault, 'Live rollback experiment. Recheck the same task and regenerate.')

    record, path = run_structured(TaskBlock('B1', task).to_dict(), task, scene, group, OUTPUT,
                                  review=review, limits=Limits(rounds=(10, 12, 12), retries=(2, 2, 5)))
    print(path)
    assert record['status'] == 'complete'
    attempts = record['attempts']
    assert not faults
    for i, a in enumerate(attempts):
        k = a['validation'].get('rollback')
        if k:
            assert a['validation']['rules']
            assert attempts[i+1]['stage'] == k
            assert len(attempts[i+1]['input']['stages']) == k - 1
    assert record['stages'][1]['durative_propositions'][0]['source'] == 'llm_estimation'
    assert any(q['result'].get('items') == [] for a in attempts for q in a['lookups'])


@pytest.mark.parametrize('case,task,edges,expected', [
    ('independent', 'Clean the living room coffee table and mop the living room floor in any order.',
     [], {'table', 'floor'}),
    ('fs', 'Only after finishing cleaning the living room coffee table may you start mopping the living room floor.',
     [('table', 'floor', 'finish_to_start')], {'table', 'floor'}),
    ('ss', 'Once cleaning the living room coffee table starts, mopping the living room floor may start. No need to wait for completion.',
     [('table', 'floor', 'start_to_start')], {'table', 'floor'}),
    ('mixed', 'Clean the living room coffee table. Mopping the living room floor may start once table cleaning starts. '
     'Only after table cleaning finishes may cleaning the living room sofa start. Independently mop the kitchen floor.',
     [('table', 'floor', 'start_to_start'), ('table', 'sofa', 'finish_to_start')],
     {'table', 'sofa', 'floor', 'kitchen'}),
    ('unspecified', 'Clean the living room coffee table and mop the living room floor.',
     [], {'table', 'floor'}),
])
def test_dependencies(inputs, case, task, edges, expected):
    scene, _, group = inputs
    record, path = run_structured(TaskBlock(case, task).to_dict(), task, scene, group, OUTPUT)
    print(path)
    has_fs = any(kind == 'finish_to_start' for _, _, kind in edges)
    assert record['status'] == 'complete'
    actions, durations, output = record['stages']
    names = {'living_room_coffee_table': 'table', 'living_room': 'floor',
             'living_room_sofa': 'sofa', 'kitchen': 'kitchen'}
    ids = {a['proposition_id']: names[a['object']] for a in actions['actions']}
    assert set(ids.values()) == expected and len(ids) == len(expected)
    assert sorted((ids[r['predecessor']], ids[r['successor']], r['type'])
                  for r in actions['relations']) == sorted(edges)
    steps = {'table': 18, 'floor': 45, 'sofa': 30, 'kitchen': 36}
    for row in durations['durative_propositions']:
        assert row['duration_steps'] == row['estimated_execution_time_s'] == steps[ids[row['proposition_id']]]
    if has_fs:
        assert 'CHOP' in record['local_formula']
        assert set(output['local_fragments']) == set(ids)
        assert len(output['ss_constraints']) == len(edges)-1
        assert output['local_tree']['op'] == ('CHOP' if case == 'fs' else 'AND')
    else:
        assert output['local_tree']['op'] == ('U' if edges else 'AND')


def test_synchronization_review(inputs):
    scene, _, group = inputs
    task = 'Start cleaning the living room coffee table and mopping the living room floor at exactly the same instant.'
    record, path = run_structured(TaskBlock('sync', task).to_dict(), task, scene, group, OUTPUT)
    print(path)
    assert record['status'] == 'needs_review' and record['local_formula'] is None
    assert record['review_request']['instruction'] == task
    assert record['review_request']['issue'] == 'unresolved'
