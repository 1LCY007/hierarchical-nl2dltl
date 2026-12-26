"""Translate Manager task blocks into local dLTL formulas."""
import argparse
import json
from pathlib import Path
import uuid

import yaml

from nl2dltl_harness.duration import scene_context
from nl2dltl_harness.scene_data import SCENE_ROOT, default_task, scene_id
from nl2dltl_harness.llm import Config
from .pipeline import translate
from .composer import compose
from nl2dltl_harness.structured import Limits
from nl2dltl_harness.group_contract import positive


def provider(row):
    return Config(model=row['model'], endpoint=row['base_url'], api_key=row['api_key'],
                  max_tokens=min(row.get('max_tokens') or 4096, 4096),
                  timeout=row.get('timeout_s') or 120)


DEFAULT_SCENE = SCENE_ROOT / 'intent-indoor-room' / 'scene.yaml'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('instruction', nargs='?', help='Override the scene default instruction')
    parser.add_argument('--scene', type=Path, default=DEFAULT_SCENE, help='Scene YAML (default: intent-indoor-room)')
    parser.add_argument('--output-dir', type=Path, default=Path('runs'))
    parser.add_argument('--memory', action='store_true')
    parser.add_argument('--max-steps', type=int, default=8)
    parser.add_argument('--workers', type=int,
                        help='Concurrency limit (default: all structured Groups, one for the baseline)')
    parser.add_argument('--structured', action='store_true', help='Run Manager, Groups and deterministic composition')
    parser.add_argument('--compose-from', type=Path, help='Compose a saved structured hierarchy.json without API calls')
    parser.add_argument('--api-file', type=Path)
    parser.add_argument('--step-seconds', type=float, default=1)
    parser.add_argument('--rounds', nargs=3, type=int)
    parser.add_argument('--retries', nargs=3, type=int, default=[2, 2, 2])
    parser.add_argument('--max-tools', type=int, default=20)
    parser.add_argument('--max-calls', type=int, default=36)
    args = parser.parse_args()
    if args.compose_from:
        if args.instruction is not None:
            parser.error('Replay uses the instruction in the saved report')
        try:
            report = json.loads(args.compose_from.read_text(encoding='utf-8-sig'))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        result = compose(report)
        path = args.output_dir / uuid.uuid4().hex / 'composition.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'composition_status': result['status'], 'record': str(path)}))
        return 0 if result['status'] == 'composed' else 1
    if args.workers is not None and args.workers < 1:
        parser.error('--workers must be positive')
    try:
        path = args.scene
        if not path.exists() and path.parent.resolve() == SCENE_ROOT and path.suffix == '.yaml':
            path = SCENE_ROOT / path.stem / 'scene.yaml'
        data = yaml.safe_load(path.read_text(encoding='utf-8'))
        scene = scene_context(data)
        if path.name == 'scene.yaml' and scene_id(scene) != path.parent.name:
            parser.error('scene_id must match the scene directory name')
        instruction = args.instruction if args.instruction is not None else default_task(data)
        if not isinstance(instruction, str) or not instruction.strip():
            parser.error('Provide an instruction or a scene with a default task')
        if args.api_file:
            api = yaml.safe_load(args.api_file.read_text(encoding='utf-8-sig'))
            config, group = provider(api['manager']), provider(api['group'])
        else:
            config = group = Config.from_env()
        limits = None
        if args.structured:
            scene['skill_duration_s'] = data.get('skill_duration_s', {})
            limits = Limits(tuple(args.rounds or [args.max_steps]*3), tuple(args.retries),
                            args.max_tools, args.max_calls)
            if not positive(args.step_seconds):
                raise ValueError
        if not (config.model and config.endpoint and config.api_key and args.max_steps > 0):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError):
        parser.error('Provide a valid scene, positive step limit and NL2DLTL provider environment.')
    report, path = translate(instruction, scene, config, args.output_dir,
                             memory=args.memory, max_steps=args.max_steps, workers=args.workers,
                             limits=limits, step_seconds=args.step_seconds, group_config=group)
    summary = dict(status=report['status'], record=str(path))
    if args.structured:
        summary['composition_status'] = report['composition']['status']
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if report['status'] == 'local_complete' else 1


if __name__ == '__main__':
    raise SystemExit(main())
