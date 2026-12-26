"""Knowledge-guided decomposition for the structured route only."""
from dataclasses import replace
from graphlib import CycleError, TopologicalSorter
import json
import time

import yaml

from nl2dltl_harness.agent import ChatAdapter
from nl2dltl_harness.group_contract import RELATIONS
from nl2dltl_harness.prompts import load_prompt
from nl2dltl_harness.tools import ToolBox, encode
from .task_blocks import parse_task_blocks, SchemaError, _require_str


def parse_plan(data, instruction, area_ids):
    fields = {'task_blocks', 'global_dependencies', 'unresolved'}
    if not isinstance(data, dict) or set(data) != fields or not all(isinstance(data[k], list) for k in fields):
        raise SchemaError('Require task_blocks, global_dependencies and unresolved arrays')
    for item in data['task_blocks']:
        if not isinstance(item, dict) or set(item) - {'block_id', 'description', 'required_areas',
                                                       'items', 'locations'}:
            raise SchemaError('Use only the specified block fields. No actions or depends_on.')
    blocks = parse_task_blocks(data, area_ids=area_ids) if data['task_blocks'] else []
    if not blocks and not data['unresolved']:
        raise SchemaError('Missing goals or unresolved explanation')
    fs = check_dependencies([b.block_id for b in blocks], data['global_dependencies'],
                            data['unresolved'], instruction)
    return [replace(b, depends_on=tuple(fs[b.block_id])) for b in blocks]


def check_dependencies(ids, edges, unresolved, instruction):
    """Check typed whole-block edges, including when replaying a report."""
    if not isinstance(edges, list) or not isinstance(unresolved, list):
        raise SchemaError('Expected structured dependency and unresolved lists')
    fs = {name: [] for name in ids}
    graph = TopologicalSorter()
    seen = set()
    for item in edges + unresolved:
        if not isinstance(item, dict) or _require_str(item, 'evidence', 'constraint') not in instruction:
            raise SchemaError('Copy an exact contiguous quote from the instruction for each constraint')
        _require_str(item, 'reason', 'constraint')
    for edge in edges:
        if set(edge) != {'predecessor', 'successor', 'type', 'evidence', 'basis', 'reason'}:
            raise SchemaError('Require whole-block edges only. Preserve narrower constraints in unresolved.')
        a, b = (_require_str(edge, k, 'edge') for k in ('predecessor', 'successor'))
        if a not in fs or b not in fs or a == b or (a, b) in seen:
            raise SchemaError('Unknown endpoint, self edge or duplicate pair')
        if edge.get('type') not in RELATIONS[1:] or edge.get('basis') not in ('explicit', 'inferred'):
            raise SchemaError('Use typed FS/SS edges with basis. Preserve unknown clauses in unresolved.')
        edge.update(predecessor=a, successor=b)
        seen.add((a, b))
        graph.add(b, a)
        if edge['type'] == 'finish_to_start':
            fs[b].append(a)
    try:
        graph.prepare()
    except CycleError as exc:
        raise SchemaError('Dependency cycle. Preserve unsupported constraints in unresolved.') from exc
    return fs


def manager_knowledge(box):
    source = 'knowledge_base/manager.yaml'
    knowledge = yaml.safe_load(box.read(source))
    if not knowledge['core'].strip():
        raise SchemaError('Missing Manager rules')
    selected = [box.item(source, 'core', knowledge['core'])]
    prior = box.prior()
    if prior:
        selected.append(prior)
    return selected


def manager_messages(instruction, scene, report, prompt, selected, memory):
    system = [prompt.content, prompt.section('structured')]
    env = scene['environment']
    skills = sorted({skill for robot in scene['robots'] for skill in robot['skills']})
    destinations = {obj['name']: area['area_id'] for area in env['areas']
                    for obj in area.get('objects', []) if 'drop' in obj.get('interactions', [])}
    request = dict(instruction=instruction, areas=env['areas'], init_state=env.get('init_state', {}),
                   available_skills=skills, placement_fixture_to_area=destinations)
    if scene.get('description'):
        request['scene_description'] = scene['description']
    if memory:
        from nl2dltl_harness.group_tools import ReviewedBox

        store = ReviewedBox(memory=True, scene=scene)
        store.stage = 0
        lookup = store.dispatch('manager', 'search_memory', encode(dict(query=instruction, limit=3)))
        report['manager_memory'] = lookup
        request['reviewed_memory'] = lookup.get('items', [])
        system.append(prompt.section('memory'))
    system.append(encode(selected))
    return [dict(role='system', content='\n\n'.join(system)), dict(role='user', content=encode(request))]


def decompose(instruction, scene, config, report, *, memory=False):
    start = time.perf_counter()
    selected = manager_knowledge(ToolBox(scene=scene))
    prompt = load_prompt('manager.system')
    history = manager_messages(instruction, scene, report, prompt, selected, memory)
    area_ids = {a['area_id'] for a in scene['environment']['areas']}
    turns = []
    report.update(instruction=instruction, global_dependencies=[], unresolved=[],
                  manager=dict(knowledge=selected, messages=history, turns=turns))
    adapter = ChatAdapter(config)
    try:
        for attempt in range(2):
            turn = {}
            turns.append(turn)
            before = time.perf_counter()
            try:
                response = adapter.step(history, [])
            finally:
                turn['seconds'] = time.perf_counter() - before
            turn.update({k: response[k] for k in ('input_tokens', 'output_tokens', 'finish')})
            history.append(dict(role='assistant', content=response['content']))
            try:
                if response['finish'] != 'stop' or not response['content']:
                    raise SchemaError('Return complete raw JSON')
                data = json.loads(response['content'])
                blocks = parse_plan(data, instruction, area_ids)
            except ValueError as exc:
                turn['error'] = str(exc)
                if attempt:
                    raise SchemaError(str(exc)) from exc
                correction = prompt.section('correction')
                history.append(dict(role='user', content=f'{correction} {exc}'))
                continue
            report.update(global_dependencies=data['global_dependencies'], unresolved=data['unresolved'],
                          task_blocks=[b.to_dict() for b in blocks])
            return blocks
    finally:
        report['manager']['seconds'] = time.perf_counter() - start
        report['manager_usage'] = usage(turns)
        report['manager_usage']['tool_calls'] = int(memory)


def usage(turns):
    result = dict(api_calls=len(turns), tool_calls=0)
    for key in ('input_tokens', 'output_tokens'):
        values = [t.get(key) for t in turns]
        result[key] = None if None in values else sum(values)
    return result
