"""Bounded single-agent translation with explicit tool history."""
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .tools import ToolBox, encode


class ChatAdapter:
    def __init__(self, config):
        self.config = config

    def step(self, history, tools):
        from openai import OpenAI
        c = self.config
        options = {}
        if c.model.startswith('deepseek-v4'):
            options['extra_body'] = {'thinking': {'type': 'disabled'}}
        with OpenAI(api_key=c.api_key, base_url=c.endpoint, timeout=c.timeout, max_retries=0) as client:
            response = client.chat.completions.create(
                model=c.model, messages=history, tools=tools or None,
                tool_choice='auto' if tools else 'none',
                temperature=c.temperature, max_tokens=c.max_tokens, **options)
        choice = response.choices[0]
        msg = choice.message
        calls = [{'id': t.id, 'type': 'function',
                  'function': {'name': t.function.name, 'arguments': t.function.arguments}}
                 for t in msg.tool_calls or []]
        usage = response.usage
        return dict(content=msg.content, calls=calls, finish=choice.finish_reason,
                    input_tokens=usage.prompt_tokens if usage else None,
                    output_tokens=usage.completion_tokens if usage else None)


def converse(record, adapter, box):
    history = record['messages']
    skill = box.read('skills/nl2dltl/SKILL.md').split('---', 2)[-1].strip()
    core = box.read('knowledge_base/core/CORE_MANUAL.md').strip()
    if not skill or not core:
        return 'missing_instructions'
    history.append({'role': 'system', 'content': skill + '\n\n' + core +
                    '\nUse only registered tools. Final answer must be raw JSON without Markdown.'})
    if box.scene is not None:
        history.append({'role': 'user', 'content': 'Robot scene data (reference only)\n' + encode(box.scene)})
    history.append({'role': 'user', 'content': record['instruction']})
    seen = set()
    for step in range(record['max_steps']):
        final_turn = step + 1 == record['max_steps']
        schemas = [] if final_turn else box.schemas
        if len(encode([history, schemas]).encode()) > record['context_bytes']:
            return 'context_limit'
        turn = dict(final_only=final_turn)
        record['turns'].append(turn)
        start = time.perf_counter()
        try:
            response = adapter.step(history, schemas)
        finally:
            turn['seconds'] = time.perf_counter() - start
        turn.update({k: response.get(k) for k in ('finish', 'input_tokens', 'output_tokens')})
        calls = response['calls']
        msg = {'role': 'assistant', 'content': response['content']}
        history.append(msg)
        if calls:
            msg['tool_calls'] = calls
            record['tool_requests'] += len(calls)
            if turn['finish'] not in ('tool_calls', 'stop'):
                return 'unexpected_stop'
            for call in calls:
                key = call['id']
                if not isinstance(key, str) or not key or len(key) > 256 or key in seen:
                    return 'invalid_call_id'
                seen.add(key)
            for call in calls:
                key, fn = call['id'], call['function']
                start = time.perf_counter()
                if final_turn:
                    return 'step_limit'
                result = box.dispatch(key, fn['name'], fn['arguments'])
                record['tools'].append(dict(call_id=key, name=fn['name'],
                                            seconds=time.perf_counter() - start,
                                            status=result['status'], code=result.get('code')))
                history.append(dict(role='tool', tool_call_id=key, content=encode(result)))
            continue
        if turn['finish'] != 'stop' or not isinstance(msg['content'], str):
            return 'unexpected_stop'
        record['raw_response'] = msg['content']
        try:
            record['parsed_output'] = json.loads(msg['content'], parse_constant=reject_constant)
            encode(record['parsed_output']).encode()
            record['validation'] = box.check(record['parsed_output'])
        except (ValueError, RecursionError):
            record['parsed_output'] = None
            record['validation']['errors'] = ['Invalid JSON or excessively nested specification']
        record['status'] = 'complete' if record['validation']['valid'] else 'invalid'
        if record['validation']['valid']:
            fragments = record['parsed_output']['local_fragments']
            placeholders = [name for name, formula in fragments.items() if formula.strip() == 'True']
            record['validation']['review_fragments'] = placeholders
            if placeholders or record['validation']['duration_issues']:
                record['status'] = 'needs_review'
        return record['status']
    return 'step_limit'


def reject_constant(value):
    raise ValueError(value)


def run_agent(instruction, config, output_dir, *, memory=False, max_steps=8,
              context_bytes=64000, adapter=None, scene=None):
    start = time.perf_counter()
    box = ToolBox(memory, instruction=instruction, scene=scene)
    record = dict(run_id=uuid.uuid4().hex, timestamp=datetime.now(timezone.utc).isoformat(),
                  mode='agentic-memory' if memory else 'agentic', instruction=instruction,
                  configuration=config.public(), max_steps=max_steps, context_bytes=context_bytes,
                  messages=[], turns=[], tools=[], tool_requests=0, versions=box.versions,
                  enabled_tools=box.enabled, status='incomplete', raw_response=None, parsed_output=None,
                  validation=dict(valid=False, semantic_verified=False, errors=[]),
                  human_evaluation={'status': 'pending'}, errors=[])
    try:
        if max_steps <= 0 or context_bytes <= 0:
            raise ValueError
        if adapter is None:
            if not (config.api_key and config.endpoint and config.model and config.timeout > 0
                    and config.max_tokens > 0 and 0 <= config.temperature <= 2):
                raise ValueError
            adapter = ChatAdapter(config)
        record['reason'] = converse(record, adapter, box)
    except Exception as exc:
        record['reason'] = type(exc).__name__
        code = getattr(exc, 'status_code', None)
        if isinstance(code, int):
            record['http_status'] = code
    if record['status'] == 'incomplete':
        record['errors'].append(record['reason'])
    record['api_calls'] = len(record['turns'])
    record['tool_invocations'] = sum(t['code'] in (None, 'source_unavailable') for t in record['tools'])
    record['rejected_calls'] = len(record['tools']) - record['tool_invocations']
    for metric in ('input_tokens', 'output_tokens'):
        values = [t.get(metric) for t in record['turns']]
        record[metric] = None if None in values else sum(values)
    record['usage_partial'] = any(record[k] is None for k in ('input_tokens', 'output_tokens'))
    record['total_seconds'] = time.perf_counter() - start
    path = Path(output_dir) / (record['run_id'] + '.json')
    path.parent.mkdir(parents=True, exist_ok=True)

    def redact(value):
        if isinstance(value, str):
            for secret in (config.api_key, config.endpoint):
                if secret:
                    value = value.replace(secret, '[REDACTED]')
        elif isinstance(value, list):
            return [redact(v) for v in value]
        elif isinstance(value, dict):
            return {k: redact(v) for k, v in value.items()}
        return value

    record = redact(record)
    path.write_text(json.dumps(record, indent=2, allow_nan=False), encoding='utf-8')
    return record, path
