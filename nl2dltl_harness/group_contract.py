"""Contracts for one block. Structural checks do not certify NL equivalence."""
from fractions import Fraction
from graphlib import CycleError, TopologicalSorter
import math
import re

from .duration import text
from .validation import Parser, RESERVED, FormulaError

RELATIONS = ('independent', 'finish_to_start', 'start_to_start')
ROUTES = {
    1: ('unknown_skill', 'unknown_object', 'missing_action', 'incorrect_relation',
        'invalid_action', 'invalid_evidence'),
    2: ('missing_duration', 'invalid_duration'),
    3: ('invalid_syntax', 'invalid_operator', 'incorrect_translation'),
}


class Issue(ValueError):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code = code
        self.rollback = next((k for k, codes in ROUTES.items() if code in codes), None)


def require(ok, code, detail):
    if not ok:
        raise Issue(code, detail)


def positive(value):
    return type(value) in (float, int) and 0 < value < math.inf


def catalog(scene):
    env = scene['environment']
    areas = {area['area_id']: area for area in env['areas']}
    objects = {name: None for name in env.get('init_state', {}).get('objects', {})}
    for area, data in areas.items():
        for obj in data.get('objects', []):
            objects[obj['name']] = area
            for item in obj.get('surface_items', []):
                objects.setdefault(item, None)
    skills = {k: v for robot in scene['robots'] for k, v in robot['skills'].items()}
    return dict(areas=areas, objects=objects, skills=skills)


def validate_actions(data, context, instruction):
    require(set(data) == {'actions', 'relations'} and isinstance(data['actions'], list)
            and data['actions'], 'missing_action', 'Expected nonempty actions and relations array')
    ids, seen = set(), set()
    for a in data['actions']:
        fields = {'proposition_id', 'skill', 'object', 'location'}
        require(isinstance(a, dict) and fields <= a.keys() <= fields | {'target', 'source_fixture', 'duration_quote'}
                and all(text(v) for v in a.values()), 'invalid_action', 'Check action fields')
        pid, skill, obj, loc = (a[k] for k in ('proposition_id', 'skill', 'object', 'location'))
        require(re.fullmatch('[A-Za-z_][A-Za-z_0-9]*', pid) and pid not in ids | RESERVED,
                'invalid_action', f'Invalid or duplicate ID {pid}')
        ids.add(pid)
        require(skill in context['skills'], 'unknown_skill', skill)
        require(loc in context['areas'], 'unknown_object', loc)
        target = a.get('target')
        require(skill not in ('drop', 'pour') or target, 'invalid_action', f'{skill} needs target')
        for name in [obj] + ([target] if target else []):
            if name == loc and skill in ('mop', 'move', 'navigate'):
                continue
            require(name in context['objects'] and context['objects'][name] in (None, loc),
                    'unknown_object', f'{name} in {loc}')
        fixture = target if skill == 'drop' else obj
        if skill == 'pour':
            require(context['objects'][obj] == loc, 'invalid_action',
                    'Use a dispenser fixture supporting pour as object, and a vessel as target')
        for item in context['areas'][loc].get('objects', []):
            if item['name'] == fixture and 'interactions' in item:
                require(skill in item['interactions'], 'invalid_action',
                        f'{fixture} does not support {skill}')
        source = a.get('source_fixture')
        if source:
            require(skill == 'pick' and any(item['name'] == source and 'pick' in item.get('interactions', [])
                    for item in context['areas'][loc].get('objects', [])),
                    'invalid_action', 'Use a pick-capable source_fixture in the selected area')
        key = skill, obj, loc, target, source
        require(key not in seen, 'invalid_action', 'Duplicate invocation. Report explicit repetition as unresolved.')
        seen.add(key)
        if 'duration_quote' in a:
            explicit_seconds(a['duration_quote'], instruction)
    return dict(data, relations=validate_relations(data['relations'], ids))


def validate_relations(relations, ids):
    require(isinstance(relations, list), 'incorrect_relation', 'Expected relations array')
    edges, independent, graph = set(), set(), TopologicalSorter()
    for r in relations:
        require(isinstance(r, dict) and text(r.get('type')), 'incorrect_relation', 'Missing edge type')
        require(r['type'] in RELATIONS, 'unresolved', f"Unsupported relation: {r}")
        require(set(r) == {'type', 'predecessor', 'successor'}, 'incorrect_relation',
                'Use predecessor and successor IDs')
        a, b = r['predecessor'], r['successor']
        require(text(a) and text(b) and a in ids and b in ids and a != b,
                'incorrect_relation', 'Expected two distinct action IDs')
        if r['type'] == 'independent':
            independent.add(frozenset((a, b)))
            continue
        require((a, b) not in edges, 'incorrect_relation', 'Repeated or conflicting edge')
        edges.add((a, b))
        graph.add(b, a)
    try:
        order = list(graph.static_order())
    except CycleError as exc:
        raise Issue('unresolved', 'Cycle or implicit synchronization requires review') from exc
    ancestors = {}
    for b in order:
        ancestors[b] = set()
        for a, target in edges:
            if target == b:
                ancestors[b].update({a}, ancestors[a])
        require(not any(frozenset((a, b)) in independent for a in ancestors[b]),
                'unresolved', 'Independence contradicts dependency path')
    return [r for r in relations if r['type'] != 'independent']


UNITS = {'s': 1, 'sec': 1, 'secs': 1, 'second': 1, 'seconds': 1, '秒': 1,
         'min': 60, 'minute': 60, 'minutes': 60, '分钟': 60, 'ms': .001}


def explicit_seconds(quote, instruction):
    match = re.fullmatch(r'(\d+(?:\.\d+)?)\s*([a-zA-Z]+|秒|分钟)', quote)
    require(match and quote in instruction and match[2].lower() in UNITS,
            'invalid_evidence', 'Quote exact numeric duration with unit from instruction')
    seconds = float(Fraction(match[1]) * Fraction(str(UNITS[match[2].lower()])))
    require(positive(seconds), 'invalid_evidence', quote)
    return seconds


def evidence(action, instruction, database, experience):
    if 'duration_quote' in action:
        q = action['duration_quote']
        return dict(source='user', seconds=explicit_seconds(q, instruction), basis=q)
    for item in database:
        row = item['payload']
        if set(row) == {'skill', 'object', 'seconds'} and positive(row['seconds']):
            return dict(source='prior_estimation', seconds=row['seconds'], basis=item)
        context = row.get('applicable_context', {})
        if any(k in context and context[k] != action.get(k) for k in ('location', 'target')):
            continue
        factor = UNITS.get(row['unit'].lower())
        if factor and positive(row['value'] * factor):
            return dict(source=row.get('source_type', 'duration_database'),
                        seconds=row['value'] * factor, basis=item)
    if positive(experience):
        return dict(source='skill_experience', seconds=experience, basis=action['skill'])
    return None


def validate_duration(data, sources, dt):
    field = 'durative_propositions'
    require(set(data) == {field} and isinstance(data[field], list),
            'invalid_duration', 'Only durative_propositions allowed')
    remaining = set(sources)
    rows = []
    for row in data[field]:
        require(isinstance(row, dict) and set(row) == {'proposition_id', 'estimated_execution_time_s', 'basis'}
                and text(row['proposition_id']) and text(row['basis']), 'invalid_duration', 'Check row keys')
        pid, seconds = row['proposition_id'], row['estimated_execution_time_s']
        require(pid in remaining and positive(seconds), 'invalid_duration', pid)
        remaining.remove(pid)
        source = sources[pid] or dict(source='llm_estimation', seconds=seconds, basis=row['basis'])
        require(seconds == source['seconds'], 'invalid_duration', f'Use supplied seconds for {pid}')
        steps = math.ceil(Fraction(str(seconds)) / Fraction(str(dt)))
        rows.append(dict(row, source=source['source'], basis=source['basis'], duration_steps=steps))
    require(not remaining, 'missing_duration', str(sorted(remaining)))
    return {field: rows, 'step_seconds': dt}


def relation_plan(actions):
    """Edges are scoped to one block. No imposed order between unrelated IDs."""
    fs, ss = [], []
    for edge in actions['relations']:
        if edge['type'] == 'finish_to_start':
            fs.append(edge)
        elif edge['type'] == 'start_to_start':
            ss.append(edge)
        elif edge['type'] != 'independent':
            raise Issue('unresolved', str(edge))
    linked = {r[k] for r in ss for k in ('predecessor', 'successor')}
    ids = [a['proposition_id'] for a in actions['actions']]
    return dict(fs=fs, ss=ss, eventual_ids=ids if fs else [p for p in ids if p not in linked])


def combine(op, terms):
    result, *rest = terms
    for term in rest:
        result = f'({result} {op} {term})'
    return result


class NonSeriesParallel(Issue):
    """No AND/CHOP factorization with one occurrence of each operand."""


def compose_fs(fragments, edges):
    """Factor the FS partial order without ordering incomparable actions."""
    parents = {pid: set() for pid in fragments}
    for edge in edges:
        parents[edge['successor']].add(edge['predecessor'])
    graph = TopologicalSorter()
    for pid in fragments:
        graph.add(pid)
    for pid, predecessors in parents.items():
        graph.add(pid, *sorted(predecessors))
    order = list(graph.static_order())
    for pid in order:
        for parent in tuple(parents[pid]):
            parents[pid].update(parents[parent])

    def components(ids, comparable):
        remaining = set(ids)
        for root in ids:
            if root not in remaining:
                continue
            remaining.remove(root)
            group = {root}
            todo = [root]
            while todo:
                a = todo.pop()
                adjacent = {b for b in remaining
                            if (a in parents[b] or b in parents[a]) == comparable}
                remaining.difference_update(adjacent)
                group.update(adjacent)
                todo.extend(adjacent)
            yield [p for p in ids if p in group]

    def build(ids):
        if len(ids) == 1:
            return fragments[ids[0]]
        # Disconnected order components run independently. Disconnected
        # incomparability components are totally ordered by their first member.
        for comparable, op in ((True, 'AND'), (False, 'CHOP')):
            parts = list(components(ids, comparable))
            if len(parts) > 1:
                return combine(op, [build(part) for part in parts])
        raise NonSeriesParallel('unresolved', f'FS order cannot be factored without extra ordering: {ids}')

    return build(order)


def formula_terms(plan, durations):
    steps = {r['proposition_id']: r['duration_steps'] for r in durations['durative_propositions']}

    def eventual(pid):
        return f'(True U <{pid},{steps[pid]}>)'

    def ss_formula(edge):
        a, b = edge['predecessor'], edge['successor']
        return f'(not <{b},1> U (<{a},{steps[a]}> AND {eventual(b)}))'

    ss = [ss_formula(edge) for edge in plan['ss']]
    return {pid: eventual(pid) for pid in steps}, ss


def validate_formula(data, actions, durations):
    plan = relation_plan(actions)
    leaves, ss = formula_terms(plan, durations)
    steps = list(leaves)

    def parse(formula):
        try:
            return Parser(formula, steps, {}).parse('local')
        except FormulaError as exc:
            raise Issue('invalid_syntax', str(exc)) from exc

    if plan['fs']:
        fragments = data.get('local_fragments')
        constraints = data.get('ss_constraints')
        require(set(data) == {'local_fragments', 'ss_constraints'} and isinstance(fragments, dict)
                and fragments.keys() == leaves.keys() and isinstance(constraints, list)
                and len(constraints) == len(ss), 'incorrect_translation',
                'Expected local_fragments by action ID and ordered ss_constraints array')
        for pid, formula in fragments.items():
            require(parse(formula) == parse(leaves[pid]), 'incorrect_translation',
                    f'Expected {leaves[pid]} for {pid}')
        for formula, expected in zip(constraints, ss):
            require(parse(formula) == parse(expected), 'incorrect_translation', f'Expected {expected}')
        # Compose checked, parenthesized terms. SS guards must see the whole block.
        body = compose_fs(leaves, plan['fs'])
        formula = combine('AND', [body, *ss])
        return dict(data, local_formula=formula, local_tree=Parser(formula, steps, {}).parse('block'),
                    validation_status='passed', referenced_propositions=list(steps),
                    execution_assumption='Planner must bind each complete invocation to its assigned interval')

    require(set(data) == {'local_formula'}, 'incorrect_translation', 'Expected only local_formula')
    tree = parse(data['local_formula'])
    # Split only the outer conjunction. The conjunction inside each SS witness is ordered.
    terms = ss + [leaves[pid] for pid in plan['eventual_ids']]
    expected = [parse(term) for term in terms]
    pending = [tree]
    while pending:
        node = pending.pop()
        if node['op'] == 'AND':
            pending.extend(node['args'])
        else:
            require(node['op'] == 'U', 'invalid_operator', 'Expected eventual or guarded SS clause')
            require(node in expected, 'incorrect_translation', f'Check clauses: {terms}')
            expected.remove(node)
    require(not expected, 'incorrect_translation', f'Missing clause from {terms}')
    return dict(data, local_tree=tree, validation_status='passed', referenced_propositions=list(steps))
