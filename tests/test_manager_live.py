"""Billable integration checks using the configured Flash service."""
from pathlib import Path
import yaml
import pytest

from hierarchy.__main__ import provider, DEFAULT_SCENE
from hierarchy.pipeline import translate
from nl2dltl_harness.structured import Limits

API = Path('llm_client/api_deepseek-flash_think.yaml')
pytestmark = pytest.mark.skipif(not API.exists(), reason='Flash configuration required')


@pytest.mark.parametrize('relation,instruction', [
    ('independent', 'Two independent goals: clean the living room sofa and mop the kitchen floor in any order.'),
    ('finish_to_start', 'Finish cleaning the living room sofa before starting to mop the kitchen floor.'),
    ('start_to_start', 'Once cleaning the living room sofa starts, mopping the kitchen floor may start. No need to wait for completion.'),
])
def test_manager(relation, instruction):
    api = yaml.safe_load(API.read_text(encoding='utf-8-sig'))
    scene = yaml.safe_load(DEFAULT_SCENE.read_text(encoding='utf8'))
    r, path = translate(instruction, scene, provider(api['manager']), 'runs/integration',
                        limits=Limits(), group_config=provider(api['group']))
    print(path)
    assert r['manager']['knowledge'][0]['id'] == 'core'
    assert len(r['manager']['knowledge']) > 1
    assert r['status'] == 'local_complete'
    composition = r['composition']
    assert 'dependency_guards' not in composition
    if relation == 'start_to_start':
        assert composition['status'] == 'needs_review'
        assert 'cross_block_ss' in composition['review_reasons']
        assert 'candidate' not in composition and 'specification' not in composition
    else:
        assert composition['status'] == 'composed'
        spec = composition['specification']['complete_specification']
        assert set(spec) == {'phi', 'Psi'}
        assert ('CHOP' in spec['phi']) == (relation == 'finish_to_start')
        assert composition['validation']['valid']
    assert len(r['local_results']) == 2
    assert r['workers'] == len(r['task_blocks']) == 2
    assert [x['group_id'] for x in r['local_results']] == ['G1', 'G2']
    assert [x['block_id'] for x in r['local_results']] == [b['block_id'] for b in r['task_blocks']]
    assert len({x['trace'] for x in r['local_results']}) == 2
    names = {}
    ids = []
    for entry in r['local_results']:
        atom, = entry['atoms'].values()
        names[atom['skill']] = entry['block_id']
        ids.append(atom['proposition_id'])
        assert atom['proposition_id'] in entry['formula']
    assert len(set(ids)) == 2
    assert set(names) == {'clean', 'mop'}
    if relation == 'independent':
        assert not r['global_dependencies']
    else:
        edge, = r['global_dependencies']
        assert edge['type'] == relation and edge['evidence'] in instruction
        assert (edge['predecessor'], edge['successor']) == (names['clean'], names['mop'])
    for block in r['task_blocks']:
        expected = ([names['clean']] if relation == 'finish_to_start'
                    and block['block_id'] == names['mop'] else [])
        assert block['depends_on'] == expected
