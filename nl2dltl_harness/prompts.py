"""Read the five translation prompts relative to the repository, independent of cwd."""
from dataclasses import dataclass
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1] / 'prompts'
FILES = {
    'manager.system': 'manager/system.yaml',
    'group.system': 'group/system.yaml',
    'group.stage1': 'group/stage1_action_refinement.yaml',
    'group.stage2': 'group/stage2_duration_estimation.yaml',
    'group.stage3': 'group/stage3_dltl_generation.yaml',
}


@dataclass(frozen=True)
class Prompt:
    name: str
    content: str
    sections: dict[str, str]

    def section(self, key):
        if key not in self.sections:
            raise ValueError(f'Missing section {key} in {FILES[self.name]}')
        return self.sections[key]


def load_prompt(name: str) -> Prompt:
    """Read once per assembly. Keep metadata and inactive branches out of messages."""
    path = ROOT / FILES[name]
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or data.get('id') != name:
        raise ValueError(f'Unexpected prompt ID in {path}')
    parts = data.get('sections', {})
    if not isinstance(parts, dict):
        raise ValueError(f'Invalid sections in {path}')
    for key in ('version', 'description', 'content'):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f'Invalid {key} in {path}')
    for key, value in parts.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f'Invalid section {key} in {path}')
    return Prompt(name, data['content'].strip(), {k: v.strip() for k, v in parts.items()})
