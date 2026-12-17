"""Replaceable lexical retrieval and explicit approval storage."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

APPROVED = {'human_approved', 'formally_validated'}
EXAMPLE_FIELDS = {'id', 'natural_language', 'atomic_propositions', 'duration_information',
                  'local_fragments', 'global_formula', 'explanation', 'tags', 'validation_status'}


def words(text):
    return set(re.findall(r'\w+', text.lower()))


def rank(records, query, limit=4):
    query_words = words(query)
    scored = [(len(query_words & words(json.dumps(r, ensure_ascii=False))), r) for r in records]
    return [r for score, r in sorted(scored, key=lambda pair: (-pair[0], pair[1]['id']))[:limit] if score > 0]


def approved(record):
    return record.get('validation_status') in APPROVED and bool(record.get('provenance'))


def load_examples(path):
    records = json.loads(Path(path).read_text(encoding='utf-8'))
    seen = set()
    for record in records:
        if not EXAMPLE_FIELDS <= record.keys():
            raise ValueError('example missing required fields')
        if record['id'] in seen:
            raise ValueError('duplicate example id')
        seen.add(record['id'])
        for key in ('atomic_propositions', 'duration_information', 'local_fragments'):
            if not isinstance(record[key], dict):
                raise ValueError(f'example {key} must be an object')
        if not isinstance(record['tags'], list) or any(not isinstance(t, str) for t in record['tags']):
            raise ValueError('example tags must be strings')
        for key in ('id', 'natural_language', 'global_formula', 'explanation'):
            if not isinstance(record[key], str) or not record[key]:
                raise ValueError(f'example {key} must be a nonempty string')
        if record['validation_status'] not in APPROVED | {'pending', 'rejected'}:
            raise ValueError('unknown example validation_status')
    return records


class MemoryStore:
    def __init__(self, directory):
        self.directory = Path(directory)

    def records(self):
        path = self.directory / 'cases.jsonl'
        return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()] if path.exists() else []

    def add(self, record):
        """Explicit human-facing write API; never called by inference."""
        required = {'id', 'kind', 'content', 'tags', 'validation_status', 'provenance'}
        if not required <= record.keys() or not approved(record):
            raise ValueError('memory requires explicit approval and provenance')
        if record['kind'] not in {'case', 'correction', 'semantic_error', 'convention'}:
            raise ValueError('unknown memory kind')
        if not isinstance(record['id'], str) or not record['id'] or not isinstance(record['tags'], list):
            raise ValueError('memory requires nonempty id and tag list')
        if not isinstance(record['content'], str) or not record['content'].strip():
            raise ValueError('memory content must be nonempty text')
        if any(not isinstance(tag, str) for tag in record['tags']):
            raise ValueError('memory tags must be strings')
        record = dict(record)
        record.setdefault('created_at', datetime.now(timezone.utc).isoformat())
        if any(r['id'] == record['id'] for r in self.records()):
            raise ValueError('duplicate memory id')
        self.directory.mkdir(parents=True, exist_ok=True)
        with (self.directory / 'cases.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + '\n')

    def retrieve(self, query, limit=4):
        return rank([r for r in self.records() if approved(r)], query, limit)
