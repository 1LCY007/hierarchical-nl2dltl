"""Select only the current scene's files. No fallback to a different scene."""
import json
import re
from pathlib import Path

SCENE_ROOT = Path(__file__).resolve().parents[1] / 'datasets' / 'scenes'


def scene_id(scene):
    value = (scene or {}).get('scene_id')
    if value is not None and (not isinstance(value, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*', value)):
        raise ValueError('Invalid scene_id')
    return value


def instructions(scene):
    """User-facing presets only, never model context or retrieval candidates."""
    sid = scene_id(scene)
    path = SCENE_ROOT / sid / 'examples.jsonl' if sid else None
    if not path or not path.is_file():
        return []
    rows = (json.loads(line) for line in path.read_text(encoding='utf8').splitlines() if line.strip())
    return [dict(id=row['id'], name=row['name'], instruction=row['instruction'])
            for row in rows if row.get('instruction') and row.get('name')]


def default_task(scene):
    return scene.get('task_description') or next(
        (row['instruction'] for row in instructions(scene) if row['id'] == 'default'), '')
