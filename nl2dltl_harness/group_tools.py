"""Stage-scoped read-only access to the existing knowledge base and scene."""
import json

from .group_contract import catalog, evidence
from .semantics import evaluate_block
from .retrieval import words
from .tools import ToolBox, encode, schema, MAX_RESULT

ACCESS = {
    1: ('search_tasks', 'query_environment', 'query_skill'),
    2: ('lookup_duration', 'query_skill_duration'),
    3: ('read_manual', 'search_knowledge', 'search_memory', 'evaluate_trace'),
}


def definition(name):
    if name == 'search_tasks':
        fields = dict(query=dict(type='string'))
        desc = 'Find applicable task patterns by short keywords. Adapt only necessary actions.'
    elif name == 'query_skill':
        fields = dict(skill=dict(type='string'))
        desc = 'Check available skill meaning, conditions, parameters and aliases.'
    elif name == 'evaluate_trace':
        fields = dict(formula=dict(type='string'), trace=dict(type='array', maxItems=32,
                      items=dict(type='array', items=dict(type='string'))))
        desc = 'Evaluate one local formula on a short trace of active ID lists. No equivalence proof.'
    elif name.startswith('query_'):
        key = 'area' if name == 'query_environment' else 'skill'
        fields = {key: dict(type='string')}
        desc = 'Exact scene lookup by ' + key
    else:
        return schema(name)
    return dict(type='function', function=dict(name=name, description=desc, parameters=dict(
        type='object', properties=fields, required=list(fields), additionalProperties=False)))


class ReviewedBox(ToolBox):
    """Keep the baseline's broader retrieval policy out of structured runs."""

    stage = None

    def entries(self, filename):
        yield from self._rows('knowledge_base/' + filename)

    def _rows(self, path):
        for line in self.read(path).splitlines():
            if line.strip():
                row = json.loads(line)
                if row.get('review_status') != 'rejected':
                    yield self.item(path, row['id'], row)

    def records(self, name, args):
        for item in super().records(name, args):
            if name != 'search_memory':
                yield item
                continue
            row = item['payload']
            if row.get('stage', 3) == self.stage:
                # Reviewer identity and the local source note stay on this machine.
                keys = ('title', 'stage', 'keywords', 'conditions', 'content', 'exceptions')
                yield dict(item, payload={k: row[k] for k in keys if k in row})

    def tasks(self, query, skills):
        terms = words(query.replace('_', ' ')) - {'the', 'a', 'and', 'in', 'to', 'one', 'of'}
        # Shared verbs alone do not establish relevance to a different object.
        generic = {'clean', 'wipe', 'prepare', 'deliver', 'open', 'put', 'take', 'clear'}
        specific = terms - generic
        matches = []
        for item in self.entries('tasks.jsonl'):
            row = item['payload']
            if not set(row['skills']) <= skills.keys():
                continue
            tokens = words(row['name'] + ' ' + row['keywords'] + ' ' + row['id'])
            if specific and not specific & tokens:
                continue
            # Prefer an equally matching single-skill reference for a narrow query.
            score = (len(terms & tokens), -len(row['skills']))
            if score[0]:
                matches.append((score, item))
        matches.sort(key=lambda pair: pair[0], reverse=True)
        return [item for score, item in matches if score == matches[0][0]][:2]

    def corrections(self, code, stage, detail):
        rules = [i for i in self.entries('corrections.jsonl')
                 if i['payload']['code'] == code and i['payload']['stage'] == stage]
        if code == 'invalid_syntax':
            selected = ('C1' if 'unknown state reference' in detail else
                        'C11' if 'CHOP' in detail or 'unsupported operator' in detail else 'C10')
            return [r for r in rules if r['id'] == selected]
        return rules


class GroupTools:
    def __init__(self, scene, memory):
        self.box = ReviewedBox(memory, scene=scene)
        self.context = catalog(self.box.scene)
        self.experience = scene.get('skill_duration_s', {})
        self.allowed = {i: [n for n in names if memory or n != 'search_memory'] for i, names in ACCESS.items()}
        if memory:
            for stage in (1, 2):
                self.allowed[stage].append('search_memory')

    def call(self, stage, key, name, raw, atoms):
        if name not in self.allowed[stage]:
            return dict(status='error', code='disabled_tool')
        self.box.stage = stage
        if name in self.box.enabled:
            return self.box.dispatch(key, name, raw)
        try:
            args = json.loads(raw)
            if not isinstance(args, dict) or set(args) != set(definition(name)['function']['parameters']['required']):
                raise ValueError
            if name == 'search_tasks':
                if not isinstance(args['query'], str) or not args['query'].strip():
                    raise ValueError
                return dict(status='ok', items=self.box.tasks(args['query'], self.context['skills']))
            if name == 'evaluate_trace':
                trace = args['trace']
                # Bound nested Until evaluation as well as input length.
                if (not isinstance(trace, list) or not all(isinstance(v, list) for v in trace)
                        or len(trace) > 32 or len(args['formula']) > 512
                        or args['formula'].count('U') + args['formula'].count('CHOP') > 4):
                    raise ValueError
                result = evaluate_block(args['formula'], list(map(set, trace)), atoms=set(atoms))
                return dict(status='ok', source='semantics.evaluate_block', satisfied=result)
            source, values = {
                'query_environment': ('environment.areas', self.context['areas']),
                'query_skill': ('robots.skills', self.context['skills']),
                'query_skill_duration': ('skill_duration_s', self.experience),
            }[name]
            ident = next(iter(args.values()))
            items = [dict(source=source, id=ident, payload=values[ident])] if ident in values else []
            if name == 'query_skill' and isinstance(ident, str):
                for item in self.box.entries('skills.jsonl'):
                    row = item['payload']
                    if (row['skill'] in values and ident.casefold() in [row['skill'], *row['aliases']]):
                        items.append(item)
            if len(encode(items)) > MAX_RESULT:
                return dict(status='error', code='result_too_large')
            return dict(status='ok', items=items)
        except (OSError, KeyError):
            return dict(status="error", code="source_unavailable")
        except (ValueError, TypeError, RecursionError):
            return dict(status='error', code='bad_arguments')

    def resolve(self, actions, instruction, log):
        sources = {}
        for action in actions:
            pid, skill = action['proposition_id'], action['skill']
            rows = []
            if 'duration_quote' not in action:
                args = dict(action=skill, object=action['object'], location=action['location'])
                if 'target' in action:
                    args['target'] = action['target']
                result = self.box.dispatch(pid, 'lookup_duration', encode(args))
                log.append(dict(name='lookup_duration', arguments=args, result=result))
                rows = result.get('items', [])
            sources[pid] = evidence(action, instruction, rows, self.experience.get(skill))
        return sources
