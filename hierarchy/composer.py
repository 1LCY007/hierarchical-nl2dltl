"""Deterministic composition of checked, action-only Group results."""
from fractions import Fraction
from math import ceil
import re

from nl2dltl_harness.duration import text
from nl2dltl_harness.group_contract import (
    NonSeriesParallel, compose_fs, explicit_seconds, formula_terms,
    positive, relation_plan, require, validate_formula, validate_relations,
)
from nl2dltl_harness.validation import Parser, RESERVED, validate
from .structured_manager import check_dependencies


def possible_duplicates(results):
    """Retain the same cross-block review check for live and saved inputs."""
    owners, duplicates = {}, []
    for entry in results:
        analysis = entry.get('review_request', {}).get('local_analysis', {})
        for atom in analysis.get('actions', entry.get('atoms', {}).values()):
            key = tuple(atom.get(k) for k in ('skill', 'object', 'location', 'target', 'source_fixture'))
            if key in owners:
                duplicates.append(dict(blocks=[owners[key], entry['block_id']], action=list(key)))
            owners[key] = entry['block_id']
    return duplicates


def _checked_tree(entry, instruction, dt):
    """Check the exported IDs, time grid, relations and actual formula on replay too."""
    bid, atoms = entry['block_id'], entry['atoms']
    require(isinstance(atoms, dict) and atoms, 'missing_actions', bid)
    for pid, action in atoms.items():
        require(re.fullmatch('[A-Za-z_][A-Za-z_0-9]*', pid) and pid not in RESERVED
                and pid == action['proposition_id']
                and all(text(action[k]) for k in ('skill', 'object', 'location')),
                'invalid_action', f'{bid}: {pid}')
    durations = entry['duration_assumptions']
    rows = durations['durative_propositions']
    require(positive(dt) and positive(durations['step_seconds']) and durations['step_seconds'] == dt
            and len(rows) == len(atoms) and {r['proposition_id'] for r in rows} == atoms.keys(),
            'invalid_duration', bid)
    for row in rows:
        pid, seconds = row['proposition_id'], row['estimated_execution_time_s']
        require(positive(seconds) and type(row['duration_steps']) is int
                and row['duration_steps'] == ceil(Fraction(str(seconds)) / Fraction(str(dt)))
                and text(row['source']), 'invalid_duration', f'{bid}: {pid}')
        quote = atoms[pid].get('duration_quote')
        if quote or row['source'] == 'user':
            require(quote and row['source'] == 'user' and explicit_seconds(quote, instruction) == seconds,
                    'invalid_evidence', pid)
    actions = dict(actions=list(atoms.values()), relations=validate_relations(entry['relations'], set(atoms)))
    plan = relation_plan(actions)
    if plan['fs']:
        leaves, ss = formula_terms(plan, durations)
        draft = dict(local_fragments=leaves, ss_constraints=ss)
    else:
        draft = dict(local_formula=entry['formula'])
    expected = validate_formula(draft, actions, durations)['local_tree']
    tree = Parser(entry['formula'], atoms, {}).parse('block')
    require(tree == expected and entry.get('local_tree', tree) == tree,
            'inconsistent_block', f'{bid}: formula, tree or dependency mismatch')
    return tree


def _compose(report):
    blocks = report['task_blocks']
    results = report['local_results']
    ids = [b['block_id'] for b in blocks]
    require(ids and all(text(k) for k in ids) and len(set(ids)) == len(ids),
            'invalid_blocks', 'Require nonempty, unique block IDs')
    entries = {e['block_id']: e for e in results}
    require(len(results) == len(ids) and entries.keys() == set(ids),
            'missing_or_duplicate_result', 'Each block requires exactly one Group result')
    for bid in ids:
        require(entries[bid]['status'] == 'complete', 'incomplete_block', bid)
    instruction = report['instruction']
    require(text(instruction) and isinstance(report['global_dependencies'], list),
            'invalid_input', 'Require an instruction and typed dependency list')
    edges = [dict(e) for e in report['global_dependencies']]
    fs = check_dependencies(ids, edges, report['unresolved'], instruction)
    for block in blocks:
        bid = block['block_id']
        if 'depends_on' in block:
            require(isinstance(block['depends_on'], list) and sorted(block['depends_on']) == sorted(fs[bid]),
                    'dependency_mismatch', bid)

    atoms, fragments, bodies, mapping = {}, {}, {}, {}
    durations = {}
    dt = entries[ids[0]]['duration_assumptions']['step_seconds']
    for i, bid in enumerate(ids, 1):
        entry = entries[bid]
        _checked_tree(entry, instruction, dt)
        require(atoms.keys().isdisjoint(entry['atoms']), 'duplicate_atom', bid)
        atoms.update(entry['atoms'])
        durations[bid] = entry['duration_assumptions']
        name = f'psi_{i}'
        require(entry.get('formula_id', name) == name, 'inconsistent_formula_id', bid)
        bodies[bid] = name
        fragments[name] = entry['formula']
        mapping[bid] = dict(expression=name, fragments=[name], atoms=list(entry['atoms']))

    # Only whole block names are legal operands. Never drop a dependency or
    # add a synthetic operand when a single-use AND/CHOP tree is impossible.
    reasons = []
    if report['unresolved']:
        reasons.append('unresolved_requirements')
    duplicates = report.get('possible_duplicate_actions') or possible_duplicates(results)
    if duplicates:
        reasons.append('possible_duplicate_actions')
    if report['status'] != 'local_complete' and not reasons:
        reasons.append('upstream_review')
    result = dict(block_map=mapping, action_bindings=atoms, review_reasons=reasons)
    if any(e['type'] == 'start_to_start' for e in edges):
        reasons.append('cross_block_ss')
    try:
        phi = compose_fs(bodies, [e for e in edges if e['type'] == 'finish_to_start'])
    except NonSeriesParallel:
        reasons.append('non_series_parallel_fs')
        phi = None
    if not phi or 'cross_block_ss' in reasons:
        return dict(result, status='needs_review', code='unrepresented_dependencies',
                    global_dependencies=edges, local_fragments=fragments,
                    unresolved=report['unresolved'], possible_duplicate_actions=duplicates,
                    validation=dict(valid=False, semantic_verified=False))

    descriptions = {pid: 'Executing ' + ' '.join(a[k] for k in
                    ('skill', 'object', 'location', 'source_fixture', 'target') if k in a)
                    for pid, a in atoms.items()}
    spec = dict(atomic_propositions=descriptions,
                duration_assumptions=dict(step_seconds=dt, by_block=durations),
                local_fragments=fragments, global_formula=phi,
                complete_specification=dict(phi=phi, Psi=fragments),
                explanation=['Block start is first action activity; end is one past last activity.',
                             'Bind each action ID to one contiguous invocation within its assigned interval.'],
                uncertainties=[])
    validation = validate(spec)
    require(validation['valid'], 'invalid_specification', str(validation['errors']))
    result.update(strategy='series_parallel', global_tree=Parser(phi, atoms, fragments).parse('global'),
                  validation=validation)
    if reasons:
        result.update(status='needs_review', candidate=spec['complete_specification'],
                      duration_assumptions=spec['duration_assumptions'],
                      unresolved=report['unresolved'], possible_duplicate_actions=duplicates)
    else:
        result.update(status='composed', specification=spec)
    return result


def compose(report):
    """Never promote a partial result or collapse an unknown constraint to independence."""
    try:
        return _compose(report)
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError) as exc:
        return dict(status='blocked', code=getattr(exc, 'code', 'invalid_input'),
                    detail=str(exc), validation=dict(valid=False, semantic_verified=False))
