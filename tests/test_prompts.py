"""Verify message construction and stage permissions without generating model responses."""
import json

import pytest
import yaml

from hierarchy.__main__ import DEFAULT_SCENE
from hierarchy.structured_manager import manager_knowledge, manager_messages
from nl2dltl_harness import prompts
from nl2dltl_harness.duration import scene_context
from nl2dltl_harness.llm import Config
from nl2dltl_harness.structured import Group, Limits
from nl2dltl_harness.tools import ToolBox


@pytest.fixture
def scene():
    return scene_context(yaml.safe_load(DEFAULT_SCENE.read_text(encoding='utf8')))


@pytest.mark.parametrize('memory', [True, False])
def test_manager_messages(scene, memory, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    prompt = prompts.load_prompt('manager.system')
    knowledge = manager_knowledge(ToolBox(scene=scene))
    instruction = 'Pick the book. {description}'
    messages = manager_messages(instruction, scene, {}, prompt, knowledge, memory)
    system = messages[0]['content']
    request = json.loads(messages[1]['content'])
    assert [m['role'] for m in messages] == ['system', 'user']
    assert request['instruction'] == instruction
    assert request['areas'] == scene['environment']['areas']
    assert request['init_state'] == scene['environment']['init_state']
    assert ('reviewed_memory' in request) == memory
    assert (prompt.section('memory') in system) == memory
    assert system.startswith(prompt.content + '\n\n')
    assert prompt.section('correction') not in system
    assert all(key in prompt.content for key in ('task_blocks', 'global_dependencies', 'unresolved'))
    assert 'depends_on' not in prompt.content
    assert set(prompt.sections) == {'memory', 'correction'}
    assert 'manager.system' not in system
    assert all(item['id'] in system for item in knowledge)


@pytest.mark.parametrize('memory', [True, False])
@pytest.mark.parametrize('context', [True, False])
def test_stage_inputs_and_tools(scene, memory, context):
    instruction = 'Pick the book for 2 seconds.'
    block = dict(block_id='B1', description=instruction, items=['book'], required_areas=['living_room'])
    if context:
        block.update(global_context=[], other_blocks=[])
    g = Group(block, instruction, scene, Config(), 0.5, Limits(), memory, None)
    tools = {1: {'query_environment', 'query_skill', 'search_tasks'},
             2: {'lookup_duration', 'query_skill_duration'},
             3: {'read_manual', 'search_knowledge', 'evaluate_trace'}}
    for stage, allowed in tools.items():
        assert set(g.tools.allowed[stage]) == allowed | ({'search_memory'} if memory else set())

    assert set(prompts.load_prompt('group.system').sections) == {'memory'}

    def prepare(stage):
        attempt = dict(lookups=[])
        messages = g.prepare(stage, attempt)
        system = messages[0]['content']
        assert '{issue_codes}' not in system and 'invalid_duration' in system
        assert ('search_memory' in system) == memory
        assert json.loads(messages[1]['content']) == attempt['input']
        assert attempt['input']['block'] == block
        return system, attempt['input']

    system, data = prepare(1)
    assert ('fixture_interactions' in data) == context
    assert ('fixture_interactions' in system) == context
    assert data['scene_prior'] == g.tools.box.prior()
    assert 'duration_quote' in system and 'durative_propositions' not in system
    action = dict(skill='pick', object='book', location='living_room',
                  proposition_id='a', duration_quote='2 seconds')
    g.record['stages'] = [dict(actions=[action], relations=[])]
    system, data = prepare(2)
    assert data['evidence']['a']['seconds'] == 2
    assert 'estimated_execution_time_s' in system and 'local_formula' not in system
    assert data['step_seconds'] == 0.5
    assert 'scene_prior' not in data


@pytest.mark.parametrize('kind', [None, 'start_to_start', 'finish_to_start'])
def test_formula_contract(scene, kind):
    g = Group(dict(block_id='B1'), 'Task', scene, Config(), 1, Limits(), False, None)
    edges = [dict(predecessor='a', successor='b', type=kind)] if kind else []
    g.record['stages'] = [
        dict(actions=[dict(proposition_id=k) for k in 'ab'], relations=edges),
        dict(durative_propositions=[dict(proposition_id=k, duration_steps=3) for k in 'ab'])]
    system, user = g.prepare(3, dict(lookups=[]))
    text = system['content']
    data = json.loads(user['content'])
    assert data['rule_sections'] == [kind or 'independent']
    assert data['allowed_holds'] == ['<a,3>', '<b,3>']
    assert 'Strong A U B' in text and 'not <B,1>' in text
    fs = kind == 'finish_to_start'
    assert ('local_fragments' in text) == fs
    assert ('ss_constraints' in text) == fs
    assert ('local_formula' in text) != fs


def test_invalid_prompt_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(prompts, 'ROOT', tmp_path)
    path = tmp_path / prompts.FILES['manager.system']
    path.parent.mkdir()
    path.write_text('id: group.system', encoding='utf8')
    with pytest.raises(ValueError, match='ID'):
        prompts.load_prompt('manager.system')
    path.write_text('id: manager.system\nversion: "1"\ndescription: test\ncontent: " "', encoding='utf8')
    with pytest.raises(ValueError, match='content'):
        prompts.load_prompt('manager.system')
