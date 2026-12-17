"""Translate Manager task blocks into local dLTL formulas."""
import argparse
import json
from pathlib import Path

import yaml

from nl2dltl_harness.duration import scene_context
from nl2dltl_harness.llm import Config
from .pipeline import translate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('instruction')
    parser.add_argument('--scene', required=True, type=Path)
    parser.add_argument('--output-dir', type=Path, default=Path('runs'))
    parser.add_argument('--memory', action='store_true')
    parser.add_argument('--max-steps', type=int, default=8)
    args = parser.parse_args()
    try:
        scene = scene_context(yaml.safe_load(args.scene.read_text(encoding='utf-8')))
        config = Config.from_env()
        if not (config.model and config.endpoint and config.api_key and args.max_steps > 0):
            raise ValueError
    except (OSError, ValueError, yaml.YAMLError):
        parser.error('Provide a valid scene, positive step limit and NL2DLTL provider environment.')
    report, path = translate(args.instruction, scene, config, args.output_dir,
                             memory=args.memory, max_steps=args.max_steps)
    print(json.dumps({'status': report['status'], 'record': str(path)}, ensure_ascii=False))
    return 0 if report['status'] == 'local_complete' else 1


if __name__ == '__main__':
    raise SystemExit(main())
