"""One Group, three bounded stages, one append-only research trace."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
import uuid

from .agent import ChatAdapter, reject_constant
from .group_contract import (Issue, relation_plan, ROUTES, positive, validate_actions,
                             validate_duration, validate_formula)
from .group_tools import GroupTools, definition
from .llm import redact
from .prompts import load_prompt
from .tools import encode


@dataclass(frozen=True)
class Limits:
    rounds: tuple = (8, 8, 8)
    retries: tuple = (2, 2, 2)
    tools: int = 20
    total: int = 36
    context_bytes: int = 64000

    def __post_init__(self):
        if (len(self.rounds) != 3 or len(self.retries) != 3
                or any(type(n) is not int or n < 0 for n in (*self.rounds, *self.retries,
                                                            self.tools, self.total, self.context_bytes))):
            raise ValueError('Invalid limits')


class Group:
    def __init__(self, block, instruction, scene, config, dt, limits, memory, review):
        if not positive(dt):
            raise ValueError('Expected positive finite step_seconds')
        self.tools = GroupTools(scene, memory)
        self.adapter = ChatAdapter(config)
        self.identifiers = {}
        self.limits, self.review = limits, review
        self.record = dict(run_id=uuid.uuid4().hex, timestamp=datetime.now(timezone.utc).isoformat(),
                           block=block, instruction=instruction, configuration=config.public(),
                           step_seconds=dt, limits=asdict(limits), versions=self.tools.box.versions,
                           enabled_tools=self.tools.allowed, stage=1, stages=[], attempts=[],
                           rounds=[0]*3, retries=[0]*3, stage_seconds=[0.0]*3,
                           api_calls=0, tool_calls=0, status='incomplete', semantic_verified=False,
                           knowledge_status='Candidate', skill_duration_s=self.tools.experience, feedback=None, local_formula=None)

    progress = None

    def notify(self, **event):
        if self.progress:
            r = self.record
            self.progress('activity', dict(block_id=r['block']['block_id'], stage=r['stage'],
                                           api_calls=r['api_calls'], tool_calls=r['tool_calls'],
                                           retries=list(r['retries']), **event))

    def reserve(self, count, tool=False):
        r = self.record
        if tool and r['tool_calls'] + count > self.limits.tools:
            raise Issue('tool_limit', 'Tool budget exhausted')
        if r['api_calls'] + r['tool_calls'] + count > self.limits.total:
            raise Issue('total_limit', 'Group budget exhausted')
        r['tool_calls' if tool else 'api_calls'] += count

    def prepare(self, stage, attempt):
        r = self.record
        data = dict(block=r['block'], instruction=r['instruction'], stages=r['stages'].copy(),
                    feedback=r['feedback'])
        attempt['input'] = data
        shared = load_prompt('group.system')
        current = load_prompt(f'group.stage{stage}')
        parts = [shared.content.replace('{issue_codes}', str(ROUTES)), current.content]
        if 'search_memory' in self.tools.allowed[stage]:
            parts.append(shared.section('memory'))
        if stage == 1:
            if self.tools.box.scene.get('description'):
                data['scene_description'] = self.tools.box.scene['description']
            prior = self.tools.box.prior()
            if prior:
                data['scene_prior'] = prior
            if 'global_context' in r['block']:
                ctx = self.tools.context
                data['fixture_interactions'] = {
                    obj['name']: obj['interactions']
                    for area in r['block'].get('required_areas', [])
                    for obj in ctx['areas'].get(area, {}).get('objects', [])
                    if 'interactions' in obj}
                initial = self.tools.box.scene['environment'].get('init_state', {})
                data['initial_open'] = {name: state for name, state in initial.get('opens', {}).items()
                                        if name in data['fixture_interactions']}
                data['initial_items'] = {name: state for name, state in initial.get('objects', {}).items()
                                         if name in r['block'].get('items', [])}
                parts.append(current.section('global_context'))
            ctx = self.tools.context
            data.update(areas=list(ctx['areas']), objects=ctx['objects'], skills=list(ctx['skills']))
            if self.identifiers:
                data['reuse_ids_for_unchanged_actions'] = list(self.identifiers.values())
        elif stage == 2:
            actions = r['stages'][0]['actions']
            self.reserve(sum('duration_quote' not in a for a in actions), tool=True)
            data.update(step_seconds=r['step_seconds'], evidence=self.tools.resolve(
                actions, r['instruction'], attempt['lookups']))
            for lookup in attempt['lookups']:
                self.notify(lookup=lookup)
            if None in data['evidence'].values():
                try:
                    data['fallback_rules'] = self.tools.box.corrections('empty_result', stage, '')
                except (OSError, KeyError, ValueError, TypeError):
                    data['fallback_rules'] = []
        else:
            data['allowed_holds'] = [
                f"<{row['proposition_id']},{row['duration_steps']}>"
                for row in r['stages'][1]['durative_propositions']]
            plan = relation_plan(r['stages'][0])
            data['plan'] = plan
            linked = {edge[k] for edge in r['stages'][0]['relations']
                      for k in ('predecessor', 'successor')}
            data['rule_sections'] = sorted({edge['type'] for edge in r['stages'][0]['relations']})
            if any(pid not in linked for pid in plan['eventual_ids']):
                data['rule_sections'].append('independent')
            core = self.tools.box.read('knowledge_base/core/CORE_MANUAL.md')
            parts.append(core.split('## Essential')[1].split('## Engineering')[0])
            output = 'fragments' if plan['fs'] else 'formula'
            parts.append(current.section(output))
        prompt = '\n\n'.join(parts)
        return [dict(role='system', content=prompt), dict(role='user', content=encode(data))]

    def converse(self, stage, attempt):
        r, idx = self.record, stage - 1
        history = self.prepare(stage, attempt)
        attempt['messages'] = history
        schemas = [definition(n) for n in self.tools.allowed[stage]]
        seen = set()
        while r['rounds'][idx] < self.limits.rounds[idx]:
            if r['rounds'][idx] + 1 == self.limits.rounds[idx]:
                schemas = []
            if len(encode([history, schemas]).encode()) > self.limits.context_bytes:
                raise Issue('context_limit', 'Context budget exhausted')
            self.reserve(1)
            r['rounds'][idx] += 1
            self.notify()
            turn = {}
            attempt['turns'].append(turn)
            start = time.perf_counter()
            try:
                response = self.adapter.step(history, schemas)
            finally:
                turn['seconds'] = time.perf_counter() - start
            turn.update({k: response[k] for k in ('input_tokens', 'output_tokens', 'finish')})
            self.notify(usage=dict(input_tokens=turn['input_tokens'], output_tokens=turn['output_tokens']))
            msg = dict(role='assistant', content=response['content'])
            history.append(msg)
            calls = response['calls']
            if not calls:
                if response['finish'] != 'stop' or not isinstance(msg['content'], str):
                    raise Issue('unexpected_stop', response['finish'])
                data = json.loads(msg['content'], parse_constant=reject_constant)
                encode(data).encode()
                if not isinstance(data, dict):
                    raise ValueError('Expected JSON object')
                attempt['output'] = data
                return data
            msg['tool_calls'] = calls
            if not schemas or response['finish'] not in ('stop', 'tool_calls'):
                raise Issue('unexpected_stop', response['finish'])
            self.reserve(len(calls), tool=True)
            atoms = [a['proposition_id'] for a in r['stages'][0]['actions']] if stage == 3 else []
            for call in calls:
                key, fn = call['id'], call['function']
                if not key or key in seen:
                    raise Issue('invalid_call_id', key)
                seen.add(key)
                result = self.tools.call(stage, key, fn['name'], fn['arguments'], atoms)
                self.notify(lookup=dict(name=fn['name'], arguments=fn['arguments'], result=result))
                history.append(dict(role='tool', tool_call_id=key, content=encode(result)))
        raise Issue('round_limit', 'Stage round budget exhausted')

    def check(self, stage, data, inputs):
        r = self.record
        if isinstance(data.get('issue'), str) and data['issue']:
            issue = Issue(data['issue'], str(data.get('detail', '')))
            if issue.code != 'unresolved' and (not issue.rollback or issue.rollback > stage):
                issue = Issue('unresolved', f"{issue.code}: {issue}")
            raise issue
        if stage == 1:
            result = validate_actions(data, self.tools.context, r['instruction'])
            block = r['block']
            outside = {skill for b in block.get('other_blocks', []) for skill in b['actions']}
            outside.difference_update(block.get('actions', []))
            for action in result['actions']:
                if action['skill'] in outside:
                    raise Issue('invalid_action', action['skill'] + ' belongs to another block')
            times = re.findall(r'(?<![.0-9])(?:[0-9]+(?:[.][0-9]+)?)\s*(?:seconds?|secs?|minutes?|min|ms|s\b|秒|分钟)',
                               block['description'], re.I)
            quotes = [a.get('duration_quote') for a in result['actions']]
            if any(t in r['instruction'] and t not in quotes for t in times):
                raise Issue('invalid_evidence', 'Check explicit times and duration_quote: ' + str(times))
        elif stage == 2:
            result = validate_duration(data, inputs['evidence'], r['step_seconds'])
        else:
            result = validate_formula(data, *r['stages'])
        if stage == 1:
            keys = ('skill', 'object', 'location', 'target', 'source_fixture')
            for action in result['actions']:
                identity = tuple(action.get(k) for k in keys)
                old = self.identifiers.get(identity)
                if old and old['proposition_id'] != action['proposition_id']:
                    raise Issue('invalid_action', 'Preserve ID ' + old['proposition_id'])
            for action in result['actions']:
                self.identifiers[tuple(action.get(k) for k in keys)] = {
                    k: v for k, v in action.items() if k != 'duration_quote'}
        if self.review:
            self.review(stage, json.loads(encode(inputs)), json.loads(encode(result)))
        return result

    def run(self):
        r = self.record
        while r['stage'] <= 3:
            stage = r['stage']
            self.notify()
            attempt = dict(stage=stage, turns=[], lookups=[])
            r['attempts'].append(attempt)
            start = time.perf_counter()
            try:
                try:
                    data = self.converse(stage, attempt)
                    result = self.check(stage, data, attempt['input'])
                except Issue:
                    raise
                except (ValueError, RecursionError, OverflowError) as exc:
                    raise Issue(('invalid_action', 'invalid_duration', 'invalid_syntax')[stage-1],
                                type(exc).__name__ + ': check JSON and nesting') from exc
                attempt.update(validation=dict(valid=True), result=result)
                r['stages'].append(result)
                r.update(stage=stage+1, feedback=None)
            except Issue as error:
                k = error.rollback
                feedback = dict(valid=False, code=error.code, detail=str(error), rollback=k)
                # Attach only matching engineering advice, never a candidate demonstration.
                try:
                    feedback['rules'] = self.tools.box.corrections(error.code, k or stage, str(error))
                except (OSError, KeyError, ValueError, TypeError):
                    feedback['rules'] = []
                    feedback['rule_error'] = 'source_unavailable'
                attempt['validation'] = feedback
                r['feedback'] = feedback
                if not k:
                    r['review_request'] = dict(block=r['block'], instruction=r['instruction'],
                                               stage=stage, issue=error.code, detail=str(error))
                    r['status'] = 'needs_review'
                    return
                del r['stages'][k-1:]
                r['stage'] = k
                if r['retries'][k-1] >= self.limits.retries[k-1]:
                    r.update(status='needs_review', reason='retry_limit')
                    return
                r['retries'][k-1] += 1
            finally:
                attempt['seconds'] = time.perf_counter() - start
                r['stage_seconds'][stage-1] += attempt['seconds']
        local = r['stages'][2]
        r.update(status='complete', stage=3, knowledge_status='Verified',
                 local_formula=local['local_formula'])


def run_structured(block, instruction, scene, config, output_dir, *, step_seconds=1,
                   limits=Limits(), memory=False, review=None, progress=None):
    start = time.perf_counter()
    group = Group(block, instruction, scene, config, step_seconds, limits, memory, review)
    group.progress = progress
    r = group.record
    try:
        group.run()
    except Exception as exc:
        r.update(reason=type(exc).__name__, http_status=getattr(exc, 'status_code', None))
        if r['attempts']:
            r['attempts'][-1]['error'] = r['reason']
    for key in ('input_tokens', 'output_tokens'):
        values = [t.get(key) for a in r['attempts'] for t in a['turns']]
        r[key] = None if None in values else sum(values)
    r['total_seconds'] = time.perf_counter() - start
    path = Path(output_dir) / (r['run_id'] + '.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(redact(r, config), ensure_ascii=True, indent=2), encoding='utf8')
    return r, path
