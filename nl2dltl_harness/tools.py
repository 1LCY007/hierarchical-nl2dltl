"""Read-only, task-local NL2dLTL tools."""
import hashlib
import json
import math
import re

from .context import ROOT
from .duration import duration_issues, scene_context
from .retrieval import EXAMPLE_FIELDS, approved, words
from .validation import validate

SECTIONS = {
    'syntax': (3, 5, 7, 11), 'semantics': (4, 6, 8),
    'durative_proposition': (4,), 'until': (5, 6), 'chop': (7, 8),
    'negation_conjunction': (3, 6, 8), 'local_global': (1, 5, 7, 11),
    'duration_modeling': (13, 9), 'translation_rules': (2, 10, 13),
    'special_cases': (12, 4, 6, 8),
}
SPECS = {
    'read_manual': ('Read Extended Manual sections by ID.', ['section'], ['query']),
    'search_knowledge': ('Search dLTL definitions and translation rules.', ['query'], ['limit']),
    'search_examples': ('Find approved examples by text or tags.', ['query'], ['limit']),
    'search_memory': ('Find human-approved cases and corrections.', ['query'], ['limit']),
    'lookup_duration': ('Find execution times for the action and target object.', ['action', 'object'], []),
    'validate_formula': ('Check draft structure and execution duration consistency.', ['specification'], []),
}
FIELDS = {
    'section': {'type': 'string', 'enum': list(SECTIONS)},
    'limit': {'type': 'integer', 'minimum': 1, 'maximum': 10},
    'specification': {'type': 'object', 'description': 'All seven Core Manual output fields'},
}
MAX_RESULT = 8000


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def digest(data):
    return hashlib.sha256(data.encode()).hexdigest()


def schema(name):
    desc, required, optional = SPECS[name]
    props = {k: FIELDS.get(k, {'type': 'string', 'minLength': 1}) for k in required + optional}
    return {'type': 'function', 'function': {'name': name, 'description': desc,
            'parameters': {'type': 'object', 'properties': props,
                           'required': required, 'additionalProperties': False}}}


def reviewed(row):
    return row.get('validation_status') == 'human_approved' and all(
        isinstance(row.get(k), str) and row[k].strip()
        for k in ('id', 'reviewer', 'date', 'source_run', 'content'))


def ranked(items, query):
    terms = words(query)
    scores = [(len(terms & words(encode(i['payload']) + ' ' + i['id'])), i) for i in items]
    return [i for score, i in sorted(scores, key=lambda x: (-x[0], x[1]['id'])) if score]


class ToolBox:
    def __init__(self, memory=False, root=ROOT, *, instruction='', scene=None):
        self.root = root
        self.instruction = instruction
        self.scene = scene_context(scene) if scene is not None else None
        self.enabled = [n for n in SPECS if memory or n != 'search_memory']
        self.schemas = [schema(n) for n in self.enabled]
        self.files = {}
        self.versions = {}

    def read(self, path):
        if path not in self.files:
            self.files[path] = (self.root / path).read_text(encoding='utf-8')
            self.versions[path] = digest(self.files[path])
        return self.files[path]

    def item(self, path, key, payload):
        return dict(source=path, id=key, version=self.versions[path], payload=payload)

    def manual(self, section=None):
        path = '../docs/NL2dLTL_MANUAL.md'
        parts = re.split(r'^## (\d+)\. ', self.read(path), flags=re.M)
        bodies = dict(zip(map(int, parts[1::2]), parts[2::2]))
        for number in SECTIONS[section] if section else range(1, 14):
            if number == 13:
                rules = 'docs/TRANSLATION_RULES.md'
                yield self.item(rules, 'translation_rules', self.read(rules))
            else:
                title, body = bodies[number].split('\n', 1)
                yield self.item(path, f'{number}. {title}', body.strip())

    def records(self, name, args):
        base = 'knowledge_base/'
        if name == 'lookup_duration':
            path = base + 'duration/duration_database.json'
            rows = json.loads(self.read(path))
            if not isinstance(rows, list):
                raise ValueError
            for row in rows:
                if (row['origin'] in ('estimated', 'empirical') and row['source'] and row['unit']
                        and type(row['value']) in (int, float) and math.isfinite(row['value'])
                        and row['value'] > 0 and all(row[k].strip().casefold() == args[k].strip().casefold()
                                                    for k in ('action', 'object'))):
                    yield self.item(path, row['id'], row)
            return
        examples = name == 'search_examples'
        path = base + ('examples/approved_examples.jsonl' if examples else 'memory/approved_cases.jsonl')
        for line in self.read(path).splitlines():
            if line.strip():
                row = json.loads(line)
                eligible = (approved(row) and EXAMPLE_FIELDS <= row.keys()) if examples else reviewed(row)
                if eligible:
                    yield self.item(path, row['id'], row)
        if not examples:
            path = base + 'memory/correction_rules.md'
            for block in re.findall(r'^\x60{3}json\s*\n(.*?)^\x60{3}', self.read(path), re.M | re.S):
                row = json.loads(block)
                if reviewed(row):
                    yield self.item(path, row['id'], row)

    def check(self, specification):
        report = validate(specification)
        report['duration_issues'] = []
        if report['valid']:
            report['duration_issues'] = list(duration_issues(specification, self.instruction, self.scene))
        return report

    def dispatch(self, call_id, name, raw):
        def error(code):
            return dict(call_id=call_id, status='error', code=code, message=code.replace('_', ' '))

        if name not in self.enabled:
            return error('disabled_tool' if name in SPECS else 'unknown_tool')
        try:
            args = json.loads(raw)
            _, required, optional = SPECS[name]
            if (not isinstance(args, dict) or not set(required) <= args.keys()
                    or set(args) - set(required + optional)):
                return error('bad_arguments')
            for key, value in args.items():
                if key == 'limit':
                    ok = type(value) is int and 1 <= value <= 10
                elif key == 'specification':
                    ok = isinstance(value, dict)
                else:
                    ok = isinstance(value, str) and bool(value.strip())
                if not ok:
                    return error('bad_arguments')
            if 'section' in args and args['section'] not in SECTIONS:
                return error('unknown_section')
            encode(args).encode()
        except (ValueError, TypeError, RecursionError):
            return error('bad_arguments')

        result = dict(call_id=call_id, status='ok', truncated=False)
        try:
            if name == 'validate_formula':
                report = self.check(args['specification'])
                issues = report.pop('duration_issues')
                errors = report.pop('errors')
                result.update(report, errors=[], duration_issues=[])
                for issue in issues:
                    result['duration_issues'].append(issue)
                    if len(encode(result)) > MAX_RESULT:
                        result['duration_issues'].pop()
                        result['truncated'] = True
                        break
                for msg in errors:
                    field, _, detail = msg.partition(': ')
                    result['errors'].append({'field': field, 'message': detail or msg})
                    if len(encode(result)) > MAX_RESULT:
                        result['errors'].pop()
                        result['truncated'] = True
                        break
                return result
            if name in ('read_manual', 'search_knowledge'):
                items = list(self.manual(args.get('section')))
                result['qualification'] = 'main.pdf section 2.1 defines interval semantics. Distinguish project conventions.'
            else:
                items = list(self.records(name, args))
            if 'query' in args:
                items = ranked(items, args['query'])
            limit = args.get('limit', 5 if name == 'search_knowledge' else
                             3 if name.startswith('search_') else 10)
            result.update(items=[], truncated=len(items) > limit)
            for item in items[:limit]:
                result['items'].append(item)
                if len(encode(result)) > MAX_RESULT:
                    result['items'].pop()
                    result['truncated'] = True
                    break
            return result
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
            return error('source_unavailable')
