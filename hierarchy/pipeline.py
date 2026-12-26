"""Manager decomposition followed by one Group translation per TaskBlock."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from graphlib import TopologicalSorter
import json
from pathlib import Path
import re
import time
import uuid

from nl2dltl_harness.agent import run_agent
from nl2dltl_harness.duration import scene_context
from nl2dltl_harness.llm import OpenAIClient, redact
from nl2dltl_harness.prompts import load_prompt
from nl2dltl_harness.validation import Parser
from nl2dltl_harness.structured import run_structured
from .task_blocks import parse_task_blocks, SchemaError, TaskBlock
from .structured_manager import decompose
from .composer import compose, possible_duplicates


def structured_block(block, instruction, scene, config, folder, *, memory, limits, step_seconds,
                     blocks, dependencies, review=None, progress=None):
    task = block.to_dict()
    task['other_blocks'] = [dict(block_id=b.block_id, actions=[], description=b.description)
                            for b in blocks if b.block_id != block.block_id]
    task['global_context'] = [e for e in dependencies if block.block_id in
                              (e['predecessor'], e['successor'])]
    result, path = run_structured(task, instruction, scene, config, folder,
                                  memory=memory, limits=limits, step_seconds=step_seconds, review=review,
                                  progress=progress)
    return export_local(block, blocks.index(block) + 1, instruction, result, path.name)


def export_local(block, index, instruction, result, trace):
    """Export a Group trace under its original Manager position, including a reviewed rerun."""
    if result['block']['block_id'] != block.block_id or result['block']['description'] != block.description:
        raise ValueError('Group trace belongs to a different block')
    metrics = {k: result[k] for k in ('api_calls', 'tool_calls', 'input_tokens', 'output_tokens',
                                      'total_seconds', 'stage_seconds')}
    entry = dict(group_id=f'G{index}', block_id=block.block_id, status=result['status'], trace=trace,
                 feedback=result['feedback'], reason=result.get('reason'), metrics=metrics)
    if result['status'] != 'complete':
        detail = result['feedback'] or result.get('reason')
        entry.update(status=result['status'],
                     review_request=dict(block_id=block.block_id, description=block.description,
                                         code=(result['feedback'] or {}).get('code', result['status']),
                                         detail=detail, source_status=result['status'],
                                         instruction=instruction))
        if result['stages']:
            entry['review_request']['local_analysis'] = result['stages'][0]
        return entry

    actions, durations, local = result['stages']
    # Local logs retain the original IDs. Export one injective namespace per block.
    ids = {a['proposition_id']: f'g{index}_{a["proposition_id"]}' for a in actions['actions']}
    formula = re.sub(r'[A-Za-z_][A-Za-z_0-9]*', lambda m: ids.get(m[0], m[0]), local['local_formula'])
    atoms = {ids[a['proposition_id']]: dict(a, proposition_id=ids[a['proposition_id']])
             for a in actions['actions']}
    rows = [dict(row, proposition_id=ids[row['proposition_id']])
            for row in durations['durative_propositions']]
    edges = [dict(edge, predecessor=ids[edge['predecessor']], successor=ids[edge['successor']])
             for edge in actions['relations']]
    entry.update(formula=formula, local_tree=Parser(formula, atoms, {}).parse('block'),
                 atoms=atoms, id_map=ids, formula_id=f'psi_{index}',
                 duration_assumptions=dict(durations, durative_propositions=rows), relations=edges)
    return entry


def summarize(report):
    results = report['local_results']
    metrics = [report.get('manager_usage', {})] + [entry.get('metrics', {}) for entry in results
                                                   if not entry.get('reused_from')]
    totals = {}
    for key in ('api_calls', 'tool_calls', 'input_tokens', 'output_tokens'):
        values = [row.get(key) for row in metrics]
        totals[key] = None if None in values else sum(values)
    report['totals'] = totals
    duplicates = possible_duplicates(results)
    report['possible_duplicate_actions'] = duplicates
    if duplicates or report.get('unresolved') or any(e['status'] == 'needs_review' for e in results):
        report['status'] = 'needs_review'


def manager(instruction, scene, config):
    prompt = load_prompt('manager.system')
    system = prompt.content + '\n\n' + prompt.section('baseline')
    template = prompt.section('baseline_input')
    environment = scene.get('environment', {})
    areas = environment.get('areas', [])
    skills = sorted({name for robot in scene['robots'] for name in robot['skills']})
    user = template.format(
        task_description=instruction,
        areas_desc=json.dumps(areas, ensure_ascii=False),
        available_skills=', '.join(skills),
        init_state=json.dumps(environment.get('init_state', {}), ensure_ascii=False),
    ) + '\n'
    response = OpenAIClient(config).generate([
        {'role': 'system', 'content': system},
        {'role': 'user', 'content': user},
    ])
    blocks = parse_task_blocks(json.loads(response['raw_response']),
                               area_ids={area['area_id'] for area in areas})
    TopologicalSorter({block.block_id: block.depends_on for block in blocks}).prepare()
    return blocks, response['usage']


def translate_block(block, instruction, scene, config, folder, *, memory=False, max_steps=8):
    """Translate one block in an isolated conversation and return its local tree."""
    prompt = load_prompt('group.system').section('baseline')
    request = prompt + '\n' + json.dumps(
        {'original_instruction': instruction, 'block': block.to_dict()}, ensure_ascii=False)
    result, trace = run_agent(request, config, folder, scene=scene, memory=memory, max_steps=max_steps)
    entry = dict(block_id=block.block_id, status=result['status'], trace=trace.name)
    spec = result['parsed_output']
    if result['validation']['valid'] and spec['global_formula'] == 'psi_1' and list(spec['local_fragments']) == ['psi_1']:
        formula = spec['local_fragments']['psi_1']
        atoms = spec['atomic_propositions']
        entry.update(formula=formula, local_tree=Parser(formula, atoms, {}).parse('local'),
                     atoms=atoms, duration_assumptions=spec['duration_assumptions'],
                     uncertainties=spec['uncertainties'])
    elif result['status'] == 'complete':
        entry.update(status='needs_review', reason='expected_one_local_formula')
    return entry


def translate(instruction, scene, config, output_dir, *, memory=False, max_steps=8, workers=None,
              limits=None, step_seconds=1, group_config=None, progress=None, revision=None):
    if workers is not None and (type(workers) is not int or workers < 1):
        raise ValueError('workers must be positive')
    start = time.perf_counter()
    experience = scene.get('skill_duration_s', {})
    scene = scene_context(scene)
    if limits is not None:
        scene['skill_duration_s'] = experience
    folder = Path(output_dir) / uuid.uuid4().hex
    folder.mkdir(parents=True)
    report = dict(status='incomplete', scene_id=scene.get('scene_id'), workers=0, configuration=config.public(), task_blocks=[],
                  global_dependencies={}, local_results=[], semantic_verified=False)
    try:
        reuse = {}
        if revision is not None:
            previous, target, description = revision
            if limits is None or previous['instruction'] != instruction:
                raise ValueError('Revision requires the original structured instruction')
            if previous.get('scene_id', scene.get('scene_id')) != scene.get('scene_id'):
                raise ValueError('Revision requires the original scene')
            blocks = [TaskBlock(**dict(b, description=description if b['block_id'] == target else b['description']))
                      for b in previous['task_blocks']]
            if target not in {b.block_id for b in blocks}:
                raise ValueError('Unknown block')
            reuse = {r['block_id']: dict(r, reused_from=r.get('reused_from', previous['record']))
                     for r in previous['local_results'] if r['block_id'] != target}
            report.update(instruction=instruction, task_blocks=[b.to_dict() for b in blocks],
                          global_dependencies=previous['global_dependencies'], unresolved=previous['unresolved'],
                          parent_record=previous['record'], revised_block=target,
                          manager_usage=dict(api_calls=0, tool_calls=0, input_tokens=0, output_tokens=0))
        elif limits is not None:
            blocks = decompose(instruction, scene, config, report, memory=memory)
        else:
            blocks, usage = manager(instruction, scene, config)
            report.update(task_blocks=[block.to_dict() for block in blocks], manager_usage=usage,
                          global_dependencies={block.block_id: list(block.depends_on) for block in blocks})
        # Each structured block gets its own Group, even when the caller caps concurrency.
        # FS/SS describe robot execution and never gate the submission of translations.
        limit = workers if workers is not None else (len(blocks) if limits is not None else 1)
        report['workers'] = min(limit, len(blocks)-len(reuse))
        if progress:
            progress('plan', dict({key: report[key] for key in
                              ('task_blocks', 'global_dependencies', 'workers', 'unresolved', 'manager_usage', 'manager_memory') if key in report},
                              manager_seconds=report.get('manager', {}).get('seconds'),
                              manager_knowledge=report.get('manager', {}).get('knowledge', [])))
        with ThreadPoolExecutor(max_workers=max(1, report['workers'])) as pool:
            fn = structured_block if limits is not None else translate_block
            options = (dict(limits=limits, step_seconds=step_seconds, blocks=blocks,
                            dependencies=report['global_dependencies'], progress=progress) if limits is not None
                       else dict(max_steps=max_steps))
            positions = {}
            ordered = [None] * len(blocks)
            for i, block in enumerate(blocks, 1):
                if block.block_id in reuse:
                    ordered[i-1] = reuse[block.block_id]
                    if progress:
                        progress('group', ordered[i-1])
                else:
                    future = pool.submit(fn, block, instruction, scene, group_config or config, folder,
                                         memory=memory, **options)
                    positions[future] = i
            for future in as_completed(positions):
                index = positions[future]
                block = blocks[index - 1]
                try:
                    entry = future.result()
                except Exception as exc:
                    entry = dict(block_id=block.block_id, status='incomplete',
                                 error_type=type(exc).__name__)
                    if limits is not None:
                        entry['group_id'] = f'G{index}'
                ordered[index - 1] = entry
                if progress:
                    progress('group', entry)
            report['local_results'] = ordered
        if blocks and all(entry['status'] == 'complete' for entry in report['local_results']):
            report['status'] = 'local_complete'
    except Exception as exc:
        report['error_type'] = type(exc).__name__
        if limits is not None and isinstance(exc, SchemaError):
            report.update(status='needs_review', unresolved=[dict(reason=str(exc), evidence=instruction)])
        status_code = getattr(exc, 'status_code', None)
        if isinstance(status_code, int):
            report['http_status'] = status_code
    if limits is not None:
        summarize(report)
        before = time.perf_counter()
        report['composition'] = compose(report)
        report['composition_seconds'] = time.perf_counter() - before
        if report['status'] == 'local_complete' and report['composition']['status'] != 'composed':
            report['status'] = 'needs_review'
        report['elapsed_seconds'] = time.perf_counter() - start
    path = folder / 'hierarchy.json'
    serialized = json.dumps(redact(redact(report, config), group_config or config), indent=2, ensure_ascii=False)
    for secret in (config.api_key, config.endpoint):
        if secret:
            # Replace the JSON-encoded value so the report remains parseable.
            serialized = serialized.replace(json.dumps(secret, ensure_ascii=False)[1:-1], '[REDACTED]')
    path.write_text(serialized, encoding='utf-8')
    return report, path
