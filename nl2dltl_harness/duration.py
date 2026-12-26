"""Execution estimates and review checks, separate from dLTL syntax."""
import math
import re

from .scene_data import scene_id


SCENE_FIELDS = ('description', 'environment', 'robots', 'skill_cost', 'skill_requirement', 'skill_aliases')


def scene_context(scene):
    """Select public scene inputs, excluding evaluation labels and other tasks."""
    if not isinstance(scene, dict):
        raise ValueError('Expected a scene mapping')
    data = {key: scene[key] for key in SCENE_FIELDS if scene.get(key) is not None}
    if scene_id(scene):
        data['scene_id'] = scene['scene_id']
    if not isinstance(data.get('robots'), list) or not data['robots']:
        raise ValueError('Expected robots with skill mappings')
    if any(not isinstance(r, dict) or not isinstance(r.get('skills'), dict)
           for r in data['robots']):
        raise ValueError('Expected robot skill mappings')
    if not isinstance(data.get('skill_cost', {}), dict):
        raise ValueError('Expected a skill_cost mapping when provided')
    return data


def text(value):
    return isinstance(value, str) and bool(value.strip())


def check_references(rows):
    """One positive reference in seconds per scene skill/object pair."""
    if not isinstance(rows, list):
        raise ValueError('Expected a list of reference times')
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {'skill', 'object', 'seconds'}:
            raise ValueError('Expected skill, object and seconds')
        skill, obj, seconds = row['skill'], row['object'], row['seconds']
        if not all(text(k) and k == k.strip() for k in (skill, obj)):
            raise ValueError('Invalid skill or object')
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds <= 0:
            raise ValueError('Seconds must be positive')
        pair = skill.casefold(), obj.casefold()
        if pair in seen:
            raise ValueError('Duplicate skill and object')
        seen.add(pair)


def action_issues(actions, scene, spec, execution_atoms):
    if not isinstance(actions, list):
        yield 'Provide duration_assumptions.actions as an array of individual skill executions.'
        return
    skills = {s for robot in scene['robots'] for s in robot['skills']} if scene else None
    referenced = set(re.findall(r'[A-Za-z_][A-Za-z_0-9]*', spec['global_formula']))
    durations = {}
    for name, formula in spec['local_fragments'].items():
        if name in referenced:
            for atom, n in re.findall(r'<\s*([A-Za-z_][A-Za-z_0-9]*)\s*,\s*(\d+)\s*>', formula):
                durations.setdefault(atom, set()).add(int(n))
    for index, row in enumerate(actions):
        label = f'actions[{index}]'
        if not isinstance(row, dict) or not all(text(row.get(k)) for k in ('skill', 'object', 'basis')):
            yield f'{label} requires one skill, an object or destination, and a basis.'
            continue
        if skills is not None and row['skill'] not in skills:
            yield f'{label} must name one available robot skill.'
        atom = row.get('atom')
        if not text(atom) or atom not in spec['atomic_propositions']:
            yield f'{label}.atom must name a declared execution proposition.'
            continue
        if atom in execution_atoms:
            yield f'{label} needs its own execution atom for this skill invocation.'
        execution_atoms.add(atom)
        source, value = row.get('source'), row.get('value')
        if source == 'unknown':
            if 'value' not in row or value is not None or row.get('unit') is not None:
                yield f'{label} unknown execution time must have null value and unit.'
            yield f'{label} has unresolved execution time for {atom}. Do not invent a duration.'
            continue
        if source not in ('explicit', 'empirical', 'estimated'):
            yield f'{label} needs an execution source. skill_cost alone is insufficient.'
        if (type(value) not in (int, float) or not 0 < value < math.inf or value != int(value)):
            yield f'{label} needs a positive integer duration. Do not silently round.'
        elif durations.get(atom) != {int(value)}:
            yield (f'{label} must use <{atom},{int(value)}> in a local fragment referenced '
                   'by the global formula. Use the same duration at every occurrence.')
        if not text(row.get('unit')) or row['unit'].strip().casefold() not in (
                's', 'sec', 'second', 'seconds', 'step', 'steps', 'execution step', 'execution steps',
                'execution_steps', '秒', '步', '执行步'):
            yield f'{label} needs seconds or execution steps for direct duration mapping.'
        if source == 'estimated' and row['object'].casefold() not in row['basis'].casefold():
            yield f'{label} explain the estimate using the named object or destination.'


def duration_issues(spec, instruction, scene):
    """Review structurally valid output without rewriting the model's formula."""
    assumptions = spec['duration_assumptions']
    execution_atoms = set()
    if scene is not None or 'actions' in assumptions:
        yield from action_issues(assumptions.get('actions'), scene, spec, execution_atoms)
    evidence = assumptions.get('hold_evidence', {})
    for name, formula in spec['local_fragments'].items():
        for match in re.finditer(r'<([^<>]+),\s*0*1\s*>', formula):
            state = match[1].strip()
            if state in execution_atoms:
                continue
            quote = evidence.get(state) if isinstance(evidence, dict) else None
            if not (text(quote) and quote in instruction and
                    re.search(r'(?i)\b(?<!\.)(?:1|one)[ -]*(?:execution[ -]*)?steps?\b'
                              r'|(?<![\d.])[1一]\s*个?\s*(?:执行)?步', quote)):
                yield (f'{name}: unsupported one-step hold for {state}. Cite the explicit '
                       'instruction in duration_assumptions.hold_evidence or leave it unresolved.')
