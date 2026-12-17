import json
from pathlib import Path

import pytest

from hierarchy.task_blocks import SchemaError, parse_task_blocks
from nl2dltl_harness.validation import FormulaError, Parser


def test_archived_blocks_validate():
    root = Path(__file__).resolve().parents[1]
    example = json.loads((root / 'datasets/historical/intent-indoor-room-blocks.json').read_text(encoding='utf-8'))
    rows = example['task_blocks'] if isinstance(example, dict) else example
    areas = {area for row in rows for area in row.get('required_areas', [])}
    blocks = parse_task_blocks(example, area_ids=areas)
    assert len(blocks) == len(rows)
    assert blocks[0].block_id == rows[0]['block_id']


def test_dangling_relation_is_rejected():
    with pytest.raises(SchemaError, match='unknown block dependency'):
        parse_task_blocks({'task_blocks': [
            {'block_id': 'B1', 'description': 'Clean the cup', 'depends_on': ['missing']}
        ]}, area_ids=set())


def test_local_syntax_tree():
    tree = Parser('(True U <(p AND not q),5>)', {'p', 'q'}, {}).parse('local')
    assert tree == {
        'op': 'U',
        'args': [
            {'op': 'True'},
            {'op': 'hold', 'duration': 5, 'state': {
                'op': 'AND', 'args': [{'op': 'ref', 'name': 'p'},
                                     {'op': 'not', 'args': [{'op': 'ref', 'name': 'q'}]}],
            }},
        ],
    }
    with pytest.raises(FormulaError):
        Parser('(<p,5> CHOP <q,2>)', {'p', 'q'}, {}).parse('local')
