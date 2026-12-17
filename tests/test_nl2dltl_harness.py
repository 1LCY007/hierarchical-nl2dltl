import copy
import json
from pathlib import Path

import pytest

from nl2dltl_harness.context import ROOT, build_context
from nl2dltl_harness.llm import Config, OpenAIClient
from nl2dltl_harness.pipeline import run
from nl2dltl_harness.retrieval import MemoryStore, load_examples
from nl2dltl_harness.validation import validate


@pytest.fixture
def output():
    return json.loads((ROOT / 'examples/offline_response.json').read_text())


def test_valid(output):
    assert validate(output) == {'valid': True, 'errors': [], 'semantic_verified': False}


@pytest.mark.parametrize('formula', ['<p,0>', '<p,-1>', '<p,1.5>', '<p,True>', '<missing,2>',
                                      '(psi_1 CHOP psi_1)', 'F <p,2>', '(<p,2> OR <p,3>)', '',
                                      '<p,2> junk', '<p,2', 'psi_1'])
def test_bad_local(output, formula):
    output['local_fragments']['psi_1'] = formula
    assert not validate(output)['valid']


@pytest.mark.parametrize('formula', ['missing', '<p,2>', '(psi_1 U psi_1)', 'not psi_1', 'True'])
def test_bad_global(output, formula):
    output['global_formula'] = formula
    assert not validate(output)['valid']


@pytest.mark.parametrize('formula', ['not <p,3>', '<not p,3>', '<(p OR not p),2>',
                                      '(True U (<p,2> AND <p,3>))'])
def test_supported_local(output, formula):
    output['local_fragments']['psi_1'] = formula
    output['complete_specification']['Psi'] = output['local_fragments']
    assert validate(output)['valid']


def test_schema_and_consistency(output):
    for key in output:
        broken = copy.deepcopy(output)
        del broken[key]
        assert not validate(broken)['valid']
    output['complete_specification']['phi'] = 'other'
    assert not validate(output)['valid']
    assert not validate([])['valid']


def test_pending_examples_excluded():
    assert load_examples(ROOT / 'examples/library.json')
    messages, metadata = build_context('Eventually hold p for three steps', 'memory')
    assert metadata['example_ids'] == []
    assert metadata['memory_ids'] == []
    assert 0 < len(metadata['manual_sections']) <= 4
    assert len(messages) == 2
    assert len(build_context('p', 'vanilla')[0]) == 1


def test_memory_approval_and_relevance(tmp_path):
    store = MemoryStore(tmp_path)
    record = dict(id='rule1', kind='correction', content='duration minimum holding',
                  tags=['duration'], validation_status='pending', provenance='reviewer/date')
    with pytest.raises(ValueError):
        store.add(record)
    record['validation_status'] = 'human_approved'
    store.add(record)
    assert store.retrieve('duration')[0]['id'] == 'rule1'
    assert not store.retrieve('unrelated')
    with pytest.raises(ValueError):
        store.add(record)


def test_pipeline_single_call_and_raw_preservation(tmp_path, output):
    class Fake:
        calls = 0
        def generate(self, messages):
            self.calls += 1
            return {'raw_response': json.dumps(output), 'usage': {'prompt_tokens': 10, 'completion_tokens': 20}}
    client = Fake()
    record, path = run('Eventually hold p for 3 steps', client, Config(model='fake'), tmp_path)
    assert client.calls == 1
    assert record['validation']['valid']
    assert json.loads(path.read_text(encoding='utf-8'))['usage']['prompt_tokens'] == 10
    assert record['inference_latency_seconds'] >= 0


def test_invalid_response_preserved(tmp_path):
    class Fake:
        def generate(self, messages):
            return {'raw_response': '```json\n{"broken":}\n```'}
    record, path = run('p', Fake(), Config(), tmp_path)
    assert not record['validation']['valid']
    assert record['raw_response'] == json.loads(path.read_text(encoding='utf-8'))['raw_response']
    assert 'JSON parse' in record['validation']['errors'][0]


def test_failures_and_secrets(tmp_path):
    class Fake:
        def generate(self, messages):
            raise RuntimeError('sensitive-key')
    record, path = run('p', Fake(), Config(api_key='sensitive-key'), tmp_path)
    assert record['errors']
    assert 'sensitive-key' not in path.read_text(encoding='utf-8')
    with pytest.raises(ValueError, match='requires'):
        OpenAIClient(Config()).generate([])


@pytest.mark.parametrize('mode', ['vanilla', 'fixed', 'retrieval', 'memory'])
def test_modes_single_generation(tmp_path, output, mode):
    class Fake:
        calls = 0
        def generate(self, messages):
            self.calls += 1
            assert messages[-1] == {'role': 'user', 'content': 'duration p'}
            return {'raw_response': json.dumps(output)}
    client = Fake()
    record, _ = run('duration p', client, Config(model='fake'), tmp_path, mode)
    assert client.calls == 1
    assert record['validation']['valid']
    assert record['validation']['semantic_verified'] is False


def test_editable_manual_and_approved_context(tmp_path):
    (tmp_path / 'examples').mkdir()
    example = copy.deepcopy(load_examples(ROOT / 'examples/library.json')[0])
    example.update(validation_status='human_approved', provenance='test reviewer')
    (tmp_path / 'examples/library.json').write_text(json.dumps([example]))
    manual = tmp_path / 'manual.md'
    manual.write_text('## Duration\nResearcher editable duration rule.\n')
    store = MemoryStore(tmp_path / 'memory')
    store.add(dict(id='reviewed', kind='convention', content='duration rule',
                   tags=['duration'], validation_status='human_approved', provenance='test reviewer'))
    assert store.records()[0]['created_at']
    messages, meta = build_context('duration', 'memory', root=tmp_path, manual=manual)
    assert meta['example_ids'] == [example['id']]
    assert meta['memory_ids'] == ['reviewed']
    assert meta['manual_sections'] == ['Duration']
    assert 'Researcher editable duration rule.' in messages[0]['content']
    manual.write_text('## Duration\nChanged duration rule.\n')
    assert 'Changed duration rule.' in build_context('duration', root=tmp_path, manual=manual)[0][0]['content']


@pytest.mark.parametrize('changes', [{'content': ''}, {'tags': [2]}])
def test_memory_rejects_unusable_content(tmp_path, changes):
    record = dict(id='reviewed', kind='correction', content='duration rule',
                  tags=['duration'], validation_status='human_approved', provenance='reviewer')
    record.update(changes)
    with pytest.raises(ValueError):
        MemoryStore(tmp_path).add(record)
