"""Scene data boundaries and retrieval contracts. No provider calls."""
import json

import pytest
import yaml

from hierarchy.__main__ import DEFAULT_SCENE
from hierarchy.structured_manager import manager_knowledge
from nl2dltl_harness.duration import scene_context
from nl2dltl_harness.group_tools import GroupTools
from nl2dltl_harness.scene_data import default_task, instructions
from nl2dltl_harness.tools import ToolBox


@pytest.fixture
def indoor():
    return scene_context(yaml.safe_load(DEFAULT_SCENE.read_text(encoding='utf8')))


def test_scene_selection(indoor):
    assert 'intent_truth' not in indoor
    assert len(instructions(indoor)) == 1
    assert 'UNO' in default_task(indoor)
    assert default_task(dict(indoor, task_description='Scene task')) == 'Scene task'
    box = ToolBox(scene=indoor)
    items = manager_knowledge(box)
    assert [i['id'] for i in items] == ['core', 'intent-indoor-room']
    assert 'scenes/intent-indoor-room/prior.yaml' in items[1]['source']
    assert 'UNO' not in str(items)
    group = GroupTools(indoor, False)
    assert group.box.prior() == items[1]
    assert 'living_room_bookshelf' in items[1]['payload']['description']
    assert not any('examples.jsonl' in f for f in box.files)
    assert all('search_examples' not in names for names in group.allowed.values())
    assert 'search_examples' not in box.enabled
    assert not group.call(1, 'task', 'search_tasks', '{"query":"coffee"}', {})['items']
    assert duration(group)[0]['payload'] == dict(skill='mop', object='kitchen', seconds=36)


def test_dltl_library_and_agent_sources(indoor, tmp_path):
    from gui import library, server

    files = {file for file in server.BOOKS.values() if file.startswith('dltl/')}
    assert files == {'dltl/manager.yaml', 'dltl/CORE_MANUAL.md',
                     'dltl/NL2dLTL_MANUAL.md', 'dltl/TRANSLATION_RULES.md'}
    assert files & library.EDIT == {'dltl/manager.yaml'}
    group = GroupTools(indoor, False)
    for file in files:
        rows, _ = library.read(server.KB / file)
        if file.endswith('.md'):
            text, = rows
            assert text.splitlines() == group.box.read('knowledge_base/' + file).splitlines()

    # Edit a temporary copy through the GUI and read it through the Manager.
    root = tmp_path / 'module'
    kb = root / 'knowledge_base'
    file = 'dltl/manager.yaml'
    (kb / 'dltl').mkdir(parents=True)
    (kb / file).write_bytes((server.KB / file).read_bytes())
    rows, version = library.read(kb / file)
    updated = dict(rows[0], core=rows[0]['core'] + 'Updated rule.')
    library.change(kb, dict(file=file, version=version, id='core', op='edit', data=updated))
    item, = manager_knowledge(ToolBox(root=root))
    assert item['source'] == 'knowledge_base/' + file
    assert item['payload'] == updated['core']

    for section, filename in [('until', 'NL2dLTL_MANUAL.md'), ('finish_to_start', 'TRANSLATION_RULES.md')]:
        reply = group.call(3, section, 'read_manual', json.dumps(dict(section=section)), {})
        assert {row['source'] for row in reply['items']} == {'knowledge_base/dltl/' + filename}


def duration(group):
    args = dict(action='mop', object='kitchen', location='kitchen')
    result = group.call(2, 'time', 'lookup_duration', json.dumps(args), {})
    assert result['status'] == 'ok'
    return result['items']


@pytest.mark.parametrize('sid', [None, 'other-scene'])
def test_no_scene_fallback(indoor, sid):
    # Even identical object and area IDs cannot select another scene's files.
    indoor['scene_id'] = sid
    group = GroupTools(indoor, False)
    assert not instructions(indoor) and not default_task(indoor)
    assert [i['id'] for i in manager_knowledge(group.box)] == ['core']
    assert group.box.prior() is None
    assert not duration(group)
    assert not group.call(1, 'task', 'search_tasks', '{"query":"coffee"}', {})['items']
    assert group.call(1, 'general', 'search_tasks', '{"query":"mop"}', {})['items']
    assert not any('intent-indoor-room' in path for path in group.box.files)


def test_scene_id_cannot_be_a_path(indoor):
    with pytest.raises(ValueError):
        scene_context(dict(indoor, scene_id='../intent-indoor-room'))


def test_scene_time_edits_reach_stage_two(indoor, tmp_path):
    from gui import library, server
    from nl2dltl_harness.group_contract import validate_duration
    from nl2dltl_harness.llm import Config
    from nl2dltl_harness.structured import Group, Limits

    kb = tmp_path / 'nl2dltl_harness' / 'knowledge_base'
    shared = kb / 'duration' / 'duration_database.json'
    shared.parent.mkdir(parents=True)
    shared.write_text('[]', encoding='utf8')
    books, editable = server.scene_books(indoor['scene_id'])
    file = books['场景时长']

    def save(seconds, index=None, obj='book'):
        row = dict(skill='pick', object=obj, seconds=seconds)
        req = dict(file=file, data=row, op='duration', id=index, version=library.read(kb / file)[1])
        library.change(kb, req, editable, indoor)

    def prepare(quote=None):
        g = Group({'block_id': 'B1'}, 'Pick the book for 2 seconds.' if quote else 'Pick the book.',
                  indoor, Config(), 1, Limits(), False, None)
        g.tools.box.root = kb.parent
        action = dict(proposition_id='p1', skill='pick', object='book', location='living_room')
        if quote:
            action['duration_quote'] = quote
        g.record.update(stage=2, stages=[dict(actions=[action], relations=[])])
        messages = g.prepare(2, dict(lookups=[]))
        return json.loads(messages[1]['content'])['evidence']['p1']

    assert prepare() is None
    save(3)
    assert prepare()['seconds'] == 3
    save(6.25, 0)
    expected = dict(skill='pick', object='book', seconds=6.25)
    assert library.read(kb / file)[0] == [expected]
    ref = prepare()
    assert ref['source'] == 'prior_estimation' and ref['basis']['payload'] == expected
    result = validate_duration(dict(durative_propositions=[
        dict(proposition_id='p1', estimated_execution_time_s=6.25, basis='reference')
    ]), {'p1': ref}, 1)
    assert result['durative_propositions'][0]['duration_steps'] == 7
    for value in [0, -1, True, 3, 'invalid']:
        with pytest.raises(library.LibraryError):
            save(value)
    with pytest.raises(library.LibraryError):
        save(5, obj='missing')
    shared.write_text(json.dumps([dict(id='test', action='pick', object='book', unit='s', value=9,
                                       origin='empirical', source='test fixture', source_reference='test',
                                       source_type='measured_execution')]), encoding='utf8')
    assert prepare()['seconds'] == 9
    assert prepare('2 seconds')['seconds'] == 2


def test_no_shots_in_prompt_templates():
    from nl2dltl_harness.context import build_context
    from nl2dltl_harness.prompts import FILES, ROOT, load_prompt

    assert {path.relative_to(ROOT).as_posix() for path in ROOT.rglob('*.yaml')} == set(FILES.values())
    assert len(FILES) == 5
    for name in FILES:
        prompt = load_prompt(name)
        for text in [prompt.content, *prompt.sections.values()]:
            for marker in ('example', 'few-shot', 'uno game', 'alice', 'bob', 'p1'):
                assert marker not in text.lower()
    for mode in ('fixed', 'retrieval'):
        messages, meta = build_context('Pick the book.', mode)
        assert 'example_ids' not in meta
        assert 'Approved examples:' not in messages[0]['content']


@pytest.mark.parametrize('stage', [0, 3])
def test_memory_is_per_scene_and_stage(indoor, tmp_path, stage):
    from gui import library, server

    kb = tmp_path / 'nl2dltl_harness' / 'knowledge_base'
    kb.mkdir(parents=True)
    other = dict(indoor, scene_id='different')
    def entries(scene):
        return server.scene_books(scene['scene_id'])

    books, editable = entries(indoor)
    file = books['场景记忆']
    data = dict(title='Check priority', conditions='test', content='Keep priority', stage=stage,
                keywords='priority', exceptions='Unspecified', source_run='test')
    query = dict(query='priority', stage=stage)
    def save(op, key=None):
        version = library.read(kb / file)[1]
        return library.change(kb, dict(file=file, data=data, version=version, op=op, id=key), editable)
    key = save('draft')['draft']['id']
    assert not library.preview(kb, query, indoor)['items']
    assert library.read(kb / entries(other)[0]['场景记忆'])[0] == []
    data['reviewer'] = 'test only'
    save('publish', key)
    assert library.preview(kb, query, indoor)['items'][0]['id'] == key
    assert not library.preview(kb, query, other)['items']
    assert not library.preview(kb, dict(query, stage=1), indoor)['items']
    with pytest.raises(library.LibraryError):
        library.change(kb, dict(file=file, op='withdraw', id=key), entries(other)[1])
    save('withdraw', key)
    assert not library.preview(kb, query, indoor)['items']


def test_history_is_scoped(tmp_path):
    from gui.library import history, LibraryError
    for i, scene in enumerate([{}, {'scene_id': 'second'}]):
        path = tmp_path / str(i).zfill(32)
        path.mkdir()
        (path / 'hierarchy.json').write_text(json.dumps(scene), encoding='utf8')
    assert [r['id'] for r in history(tmp_path, None, 'second', 'original')] == ['1'.zfill(32)]
    with pytest.raises(LibraryError):
        history(tmp_path, '0'*32, 'second', 'original')


def test_review_memory_requires_publication(indoor, tmp_path, monkeypatch):
    from gui import library, server

    kb = tmp_path / 'nl2dltl_harness' / 'knowledge_base'
    kb.mkdir(parents=True)
    sid = indoor['scene_id']
    books, editable = server.scene_books(sid)
    file = books['场景记忆']
    ref = dict(record='runs/abc/hierarchy.json', timestamp='2026-01-01', target='B1')
    monkeypatch.setattr(server, 'state', dict(phase='done', record=ref['record'], scene_file=sid,
                                             reviews=[dict(timestamp=ref['timestamp'], target='B1')]))
    server.check_review_ref(dict(review_ref=ref), sid)
    with pytest.raises(library.LibraryError):
        server.check_review_ref(dict(review_ref=dict(ref, target=None)), sid)
    with pytest.raises(library.LibraryError):
        server.check_review_ref(dict(review_ref=ref), 'another-scene')

    data = dict(title='Duration', conditions='When explicit', content='A draft', stage=2,
                keywords='duration', exceptions='None', source_run='test')
    query = dict(stage=2, query='duration')

    def change(op, key=None, **kwargs):
        version = library.read(kb / file)[1]
        return library.change(kb, dict(file=file, data=data, version=version, op=op, id=key, **kwargs),
                              editable, indoor)

    draft = change('draft', review_ref=ref)['draft']
    assert draft['review_ref'] == ref and draft['validation_status'] == 'pending'
    with pytest.raises(library.LibraryError):
        change('draft', review_ref=ref)
    data.update(content='Use explicit duration', reviewer='')
    change('draft', draft['id'])
    with pytest.raises(library.LibraryError):
        change('publish', draft['id'])
    assert not library.preview(kb, query, indoor)['items']
    data.update(reviewer='test reviewer')
    change('publish', draft['id'])
    assert library.read(kb / file)[0][0]['review_ref'] == ref
    payload = library.preview(kb, query, indoor)['items'][0]['payload']
    assert payload['content'] == data['content']
    assert 'review_ref' not in payload and 'reviewer' not in payload
    assert not library.preview(kb, dict(query, stage=1), indoor)['items']


def test_library_field_permissions(tmp_path):
    from gui import library

    row = dict(id='a', skill='clean', meaning='before', aliases=['wash'], review_status='draft')
    assert library.editable_fields(row) == ['meaning', 'aliases']
    assert not library.editable_fields(dict(row, validation_status='human_approved'))
    kb = tmp_path / 'src' / 'knowledge_base'
    kb.mkdir(parents=True)
    path = kb / 'skills.jsonl'
    path.write_text(json.dumps(row), encoding='utf8')
    req = dict(file=path.name, op='edit', id='a', version=library.read(path)[1])
    with pytest.raises(library.LibraryError):
        library.change(kb, dict(req, data=dict(row, skill='other')))
    library.change(kb, dict(req, data=dict(row, meaning='after')))
    assert library.read(path)[0][0]['meaning'] == 'after'


def test_shared_log_redaction():
    from nl2dltl_harness.llm import Config, redact

    config = Config(api_key='private-key', endpoint='private-host')
    record = {'authorization': 'hidden', 'messages': ['private-key private-host', 'keep this']}
    assert redact(record, config) == {'authorization': '[REDACTED]',
                                      'messages': ['[REDACTED] [REDACTED]', 'keep this']}
