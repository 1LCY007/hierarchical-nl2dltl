import argparse
import json
from pathlib import Path
from .context import ROOT
from .llm import Config, OpenAIClient
from .pipeline import run


def main():
    parser = argparse.ArgumentParser(description='NL2dLTL harness')
    parser.add_argument('instruction')
    parser.add_argument('--mode', choices=['vanilla', 'fixed', 'retrieval', 'memory', 'agentic', 'agentic-memory'], default='retrieval')
    parser.add_argument('--max-steps', type=int, default=8)
    parser.add_argument('--context-bytes', type=int, default=64000)
    parser.add_argument('--api-config', type=Path, help='Agent only: YAML provider configuration')
    parser.add_argument('--profile', help='Section of --api-config with model, base_url and api_key')
    parser.add_argument('--scene', type=Path, help='Agent only: YAML scene for per-skill execution estimates')
    parser.add_argument('--response-file', type=Path, help='Offline fixture; performs no API call')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'output')
    args = parser.parse_args()
    config = Config.from_env()
    scene = None
    if args.scene:
        if not args.mode.startswith('agentic'):
            parser.error('--scene requires an agent mode')
        try:
            import yaml
        except ImportError:
            parser.error('--scene requires PyYAML')
        try:
            from .duration import scene_context
            scene = scene_context(yaml.safe_load(args.scene.read_text(encoding='utf8')))
        except (OSError, ValueError, yaml.YAMLError):
            parser.error('cannot load scene. Check the scene file and robot skills')
    if args.api_config or args.profile:
        if not (args.mode.startswith('agentic') and args.api_config and args.profile):
            parser.error('use --api-config and --profile together in an agent mode')
        try:
            import yaml
            profile = yaml.safe_load(args.api_config.read_text(encoding='utf8'))[args.profile]
            config.model, config.endpoint, config.api_key = (
                profile[k] for k in ('model', 'base_url', 'api_key'))
            if not all(isinstance(v, str) and v.strip() for v in
                       (config.model, config.endpoint, config.api_key)):
                raise ValueError
        except Exception:
            parser.error('cannot load provider profile. Check PyYAML, path, section and required fields')
    if args.mode.startswith('agentic'):
        from .agent import run_agent
        if args.response_file:
            parser.error('--response-file is only available for single-call baselines')
        record, path = run_agent(args.instruction, config, args.output_dir,
                                 memory=args.mode == 'agentic-memory', max_steps=args.max_steps,
                                 context_bytes=args.context_bytes, scene=scene)
        print(json.dumps(dict(record=str(path), **{k: record[k] for k in
                         ('status', 'reason', 'api_calls', 'tool_invocations', 'validation')}), indent=2))
        return 0 if record['status'] == 'complete' else 1
    if args.response_file:
        class OfflineClient:
            def generate(self, messages):
                return {'raw_response': args.response_file.read_text(encoding='utf-8'), 'usage': None}
        client = OfflineClient()
        config.model = 'offline-fixture'
    else:
        client = OpenAIClient(config)
    record, path = run(args.instruction, client, config, args.output_dir, args.mode)
    print(json.dumps({'record': str(path), 'validation': record['validation'], 'errors': record['errors']}, indent=2))
    return 0 if record['validation']['valid'] and not record['errors'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
