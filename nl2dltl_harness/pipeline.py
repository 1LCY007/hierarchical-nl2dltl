import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from .context import build_context
from .validation import validate


def run(instruction, client, config, output_dir, mode='retrieval', **context_options):
    record = {'run_id': uuid.uuid4().hex, 'timestamp': datetime.now(timezone.utc).isoformat(),
              'instruction': instruction, 'configuration': config.public(), 'mode': mode,
              'raw_response': None, 'parsed_output': None, 'usage': None,
              'validation': {'valid': False, 'errors': [], 'semantic_verified': False},
              'errors': [], 'warnings': [], 'inference_latency_seconds': None}
    started = None
    try:
        messages, metadata = build_context(instruction, mode, **context_options)
        record.update(metadata)
        record['messages'] = messages
        started = time.perf_counter()
        result = client.generate(messages)
        record['inference_latency_seconds'] = time.perf_counter() - started
        record.update(result)
        try:
            record['parsed_output'] = json.loads(record['raw_response'])
        except (ValueError, TypeError) as exc:
            record['validation']['errors'] = [f'JSON parse: {exc}']
        else:
            record['validation'] = validate(record['parsed_output'])
    except Exception as exc:
        if started is not None and record['inference_latency_seconds'] is None:
            record['inference_latency_seconds'] = time.perf_counter() - started
        # Provider exception messages can expose request headers or credential URLs.
        record['errors'].append(f'{type(exc).__name__}: inference/context failed; check local configuration')
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (record['run_id'] + '.json')
    serialized = json.dumps(record, ensure_ascii=False, indent=2)
    if config.api_key:
        serialized = serialized.replace(config.api_key, '[REDACTED]')
    path.write_text(serialized, encoding='utf-8')
    return record, path
