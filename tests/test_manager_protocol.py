"""Checks on the dependency contract, without invoking a model."""
import pytest

from hierarchy.structured_manager import parse_plan
from hierarchy.task_blocks import SchemaError


TASK = 'Start B once A starts. Finish B before C.'


def edge(a, b, kind, evidence):
    return dict(predecessor=a, successor=b, type=kind, evidence=evidence,
                basis='explicit', reason='Quoted order')


def plan():
    return dict(task_blocks=[dict(block_id=k, description=k) for k in 'ABC'],
                global_dependencies=[edge('A', 'B', 'start_to_start', 'Start B once A starts.'),
                                     edge('B', 'C', 'finish_to_start', 'Finish B before C.')],
                unresolved=[])


def test_only_fs_projects_to_legacy_field():
    blocks = parse_plan(plan(), TASK, set())
    assert [b.depends_on for b in blocks] == [(), (), ('B',)]


@pytest.mark.parametrize('change', [
    {'successor': 'X'}, {'predecessor': 'B'}, {'type': 'unknown'},
    {'evidence': 'invented'}, {'basis': 'unknown'}
])
def test_reject_invalid_edge(change):
    data = plan()
    data['global_dependencies'][0].update(change)
    with pytest.raises(SchemaError):
        parse_plan(data, TASK, set())


def test_cycle_and_conflicting_pair():
    for a, b in [('C', 'A'), ('A', 'B')]:
        data = plan()
        data['global_dependencies'].append(edge(a, b, 'finish_to_start', TASK))
        with pytest.raises(SchemaError):
            parse_plan(data, TASK, set())


def test_unsupported_instruction_remains_unresolved():
    text = 'Start both at exactly the same instant.'
    data = dict(task_blocks=[], global_dependencies=[],
                unresolved=[dict(evidence=text, reason='Exact synchronization')])
    assert parse_plan(data, text, set()) == []
    data['unresolved'] = []
    with pytest.raises(SchemaError, match='Missing goals'):
        parse_plan(data, text, set())
    del data['unresolved']
    with pytest.raises(SchemaError):
        parse_plan(data, text, set())
