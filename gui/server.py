"""Local, single-user live translation UI. No replay or general file serving."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from copy import deepcopy
from datetime import datetime, timezone
from time import time
from pathlib import Path
from threading import Lock, Thread
from urllib.parse import unquote, urlsplit

import yaml
from . import library

from hierarchy.__main__ import DEFAULT_SCENE, provider
from hierarchy.pipeline import translate
from nl2dltl_harness.duration import scene_context
from nl2dltl_harness.scene_data import SCENE_ROOT, default_task, instructions, scene_id
from nl2dltl_harness.llm import redact
from nl2dltl_harness.structured import Limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
KB = ROOT / 'nl2dltl_harness/knowledge_base'
LOCAL = ROOT / 'llm_client/api_deepseek-flash_think.yaml'
BOOKS = {
    'Manager': 'dltl/manager.yaml',
    'dLTL 核心手册': 'dltl/CORE_MANUAL.md',
    'dLTL 数学规范': 'dltl/NL2dLTL_MANUAL.md',
    'dLTL 转换规则': 'dltl/TRANSLATION_RULES.md',
    '任务': 'tasks.jsonl',
    '技能': 'skills.jsonl',
    '纠错': 'corrections.jsonl',
}
DEFAULT_ID = DEFAULT_SCENE.parent.name
SCENES = {path.parent.name: path for path in sorted(SCENE_ROOT.glob('*/scene.yaml')) if path.is_file()}
HOST = '127.0.0.1:5173'
lock = Lock()
state = {'phase': 'idle'}
LAST = ROOT / 'runs/gui-latest.txt'


def scene_books(sid):
    books, editable = {}, set(library.EDIT)
    for label, name in (
        ('场景先验', 'prior.yaml'),
        ('场景时长', 'duration_database.json'),
        ('场景示例', 'examples.jsonl'),
        ('场景记忆', library.CASES),
    ):
        file = f'../../datasets/scenes/{sid}/{name}'
        if name in (library.CASES, 'duration_database.json') or (KB / file).is_file():
            books[label] = file
            editable.add(file)
    return books, editable


def restore_latest():
    """Resume review of the last completed GUI run, only when explicitly opened."""
    if not LAST.is_file():
        return
    try:
        name = LAST.read_text(encoding='ascii').strip()
        if len(name) != 32 or any(c not in '0123456789abcdef' for c in name):
            return
        folder = LAST.parent / name
        saved = json.loads((folder / 'gui.json').read_text(encoding='utf8'))
        if saved.get('scene_file') == DEFAULT_ID + '.yaml':
            saved['scene_file'] = DEFAULT_ID
        if saved.get('composition'):
            saved['composition'] = library.current_composition(saved)
            if saved['composition']['status'] != 'composed' and saved.get('status') == 'local_complete':
                saved['status'] = 'needs_review'
        saved['record'] = str((folder / 'hierarchy.json').relative_to(ROOT))
        reviews = folder / 'reviews.jsonl'
        if reviews.exists():
            saved['reviews'] = [json.loads(line) for line in reviews.read_text(encoding='utf8').splitlines() if line]
        state.update(saved)
    except (ValueError, OSError, TypeError):
        print('Cannot restore previous GUI run. Original records remain in runs/.')


def scene(name=DEFAULT_ID):
    data = yaml.safe_load(SCENES[name].read_text(encoding='utf8'))
    context = scene_context(data)
    if scene_id(context) != name:
        raise ValueError('scene_id must match its folder')
    context['skill_duration_s'] = data.get('skill_duration_s', {})
    return context, default_task(data)


def models(req):
    if req['mode'] == 'local':
        data = yaml.safe_load(LOCAL.read_text(encoding='utf-8-sig'))
        return provider(data['manager']), provider(data['group'])
    if req['mode'] != 'custom':
        raise ValueError
    url, key, model = (req[k].strip() for k in ('url', 'key', 'model'))
    parsed = urlsplit(url)
    if (not key or not model or not parsed.hostname or parsed.username is not None
            or parsed.query or parsed.fragment or parsed.scheme != 'https' and not (
                parsed.scheme == 'http' and parsed.hostname in ('localhost', '127.0.0.1', '::1'))):
        raise ValueError
    config = provider(dict(base_url=url, api_key=key, model=model))
    return config, config


def save_review(req):
    """Called under the state lock. Keep human decisions separate from model outputs."""
    target = req['target']
    if target is not None and target not in [b['block_id'] for b in state['task_blocks']]:
        raise ValueError
    score, decision = req['score'], req['decision']
    issues = req['issues']
    if ((score is not None and (type(score) is not int or not 1 <= score <= 5))
            or decision not in ('accept', 'revise', 'reject', 'pending')
            or not isinstance(issues, list) or len(issues) != (0 if target else len(state.get('unresolved', [])))
            or any(x not in ('confirm', 'change', 'pending') for x in issues)
            or not req['revision'].strip() or not isinstance(req['comment'], str)):
        raise ValueError
    if decision == 'accept' and any(x != 'confirm' for x in issues):
        raise ValueError
    row = dict(timestamp=datetime.now(timezone.utc).isoformat(), target=target, score=score,
               decision=decision, issues=issues, revision=req['revision'].strip(), comment=req['comment'])
    with (ROOT / state['record']).with_name('reviews.jsonl').open('a', encoding='utf8') as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    state['reviews'].append(row)
    return row


def check_review_ref(req, name):
    """Bind a review handoff to a saved decision in the selected scene."""
    ref = req.get('review_ref')
    if ref is None:
        return
    if (not isinstance(ref, dict) or state['phase'] != 'done'
            or name != state.get('scene_file', DEFAULT_ID)
            or ref.get('record') != state['record']
            or not any(ref == dict(record=state['record'], timestamp=r['timestamp'], target=r['target'])
                       for r in state['reviews'])):
        raise library.LibraryError('找不到对应的审核记录，请重新打开原任务。')


def execute(task, context, manager, group, memory, revision):
    def safe(obj):
        return redact(redact(obj, manager), group)

    def progress(event, data):
        data = safe(data)
        with lock:
            state['version'] += 1
            if event == 'plan':
                state.update(phase='groups', **data)
            elif event == 'activity':
                live = state['activity'].setdefault(data['block_id'], dict(lookups=[], input_tokens=0, output_tokens=0))
                for key, value in data.pop('usage', {}).items():
                    live[key] = None if value is None or live[key] is None else live[key] + value
                if 'lookup' in data:
                    live['lookups'].append(dict(stage=data['stage'], **data.pop('lookup')))
                live.update(data)
            else:
                state['local_results'].append(data)

    try:
        report, path = translate(task, context, manager, ROOT / 'runs', limits=Limits(),
                                 group_config=group, memory=memory, progress=progress, revision=revision)
        result = safe({k: v for k, v in report.items() if k != 'manager'})
        with lock:
            state.update(phase='done', record=str(path.relative_to(ROOT)), **result)
            try:
                path.with_name('gui.json').write_text(json.dumps(state, ensure_ascii=False), encoding='utf8')
                LAST.write_text(path.parent.name, encoding='ascii')
            except OSError:
                state['storage_error'] = '未能保存界面快照，重启后请查看运行目录。'
    except Exception as exc:
        with lock:
            state.update(phase='failed', error_type=type(exc).__name__)


class Handler(BaseHTTPRequestHandler):
    def send(self, value, code=200, mime='application/json'):
        if mime == 'application/json':
            value = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(value)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(value)

    def do_GET(self):
        if self.headers.get('Host') != HOST:
            return self.send({}, 403)
        if self.path == '/library.js':
            return self.send((HERE / 'library.js').read_bytes(), mime='text/javascript')
        if self.path in ('/', '/app.js'):
            name, mime = ('index.html', 'text/html') if self.path == '/' else ('app.js', 'text/javascript')
            return self.send((HERE / name).read_bytes(), mime=mime)
        if self.path == '/state':
            with lock:
                snapshot = deepcopy(state)
                snapshot.setdefault('local_results', [])
            return self.send(snapshot)
        try:
            name = unquote(self.headers.get('X-Scene', DEFAULT_ID))
            context, task = scene(name)
            sid = scene_id(context)
            scoped, editable = scene_books(sid)
            books = {**BOOKS, **scoped}
            if self.path == '/scene':
                return self.send(dict(areas=[a['area_id'] for a in context['environment']['areas']],
                                      robots=[r['robot_id'] for r in context['robots']],
                                      skills=sorted({s for r in context['robots'] for s in r['skills']}),
                                      scene_id=sid, description=context.get('description', ''), examples=instructions(context), task=task))
            if self.path == '/info':
                return self.send(dict(local=LOCAL.is_file(), books=list(books), sceneBooks=list(scoped),
                                      description=context.get('description', ''),
                                      scenes=list(SCENES), selected=name, scene_id=sid,
                                      memoryBook=list(books).index('场景记忆')))
            for i, file in enumerate(books.values()):
                if self.path == f'/book/{i}':
                    rows, version = library.read(KB / file)
                    choices = library.duration_choices(context) if file == scoped['场景时长'] else None
                    fields = {}
                    if file in editable and file != scoped['场景记忆'] and choices is None:
                        fields = {row['id']: library.editable_fields(row) for row in rows}
                    return self.send(dict(file=file, rows=rows, version=version, editableFields=fields,
                                          memory=file == scoped['场景记忆'], durationChoices=choices))
        except (ValueError, TypeError, KeyError, OSError, yaml.YAMLError):
            return self.send({'error': '场景或资料文件不可用，请检查文件和场景 ID。'}, 400)
        self.send({}, 404)

    def do_POST(self):
        if (self.path not in ('/run', '/review', '/history', '/change', '/summarize', '/memory-preview') or self.headers.get('Host') != HOST
                or self.headers.get('Origin') != 'http://' + HOST
                or self.headers.get_content_type() != 'application/json'):
            return self.send({}, 403)
        try:
            size = int(self.headers['Content-Length'])
            if not 0 < size <= 65536:
                raise ValueError
            req = json.loads(self.rfile.read(size))
            name = unquote(self.headers.get('X-Scene', DEFAULT_ID))
            if self.path in ('/history','/change','/summarize','/memory-preview'):
                try:
                    context, _ = scene(name)
                    if self.path == '/memory-preview':
                        result = library.preview(KB, req, context)
                    elif self.path == '/history':
                        result = library.history(LAST.parent, req.get('id'), name, DEFAULT_ID)
                    elif self.path == '/change':
                        with lock:
                            if state['phase'] in ('manager','groups'):
                                return self.send({'error':'翻译结束后再保存，避免同一轮读取不同版本。'},409)
                            check_review_ref(req, name)
                            _, editable = scene_books(scene_id(context))
                            result = library.change(KB, req, editable, context)
                    else:
                        with lock:
                            check_review_ref(req, name)
                        result = library.summarize(req, models(req)[1])
                except library.LibraryError as e:
                    return self.send({'error':str(e)},400)
                except (TypeError, ValueError, KeyError, AttributeError):
                    return self.send({'error':'请检查字段、材料或模型配置。'},400)
                except Exception:
                    return self.send({'error':'操作失败，请检查本地文件或模型连接。原内容未更改。'},400)
                return self.send(result)
            if self.path == '/review':
                with lock:
                    if state['phase'] != 'done' or state['record'] != req['record']:
                        return self.send({'error': '结果已变化，请重新打开当前结果。'}, 409)
                    try:
                        row = save_review(req)
                    except (ValueError, KeyError, TypeError, AttributeError, OSError):
                        return self.send({'error': '请检查评分、未决项和修改内容，或检查运行目录写入权限。'}, 400)
                return self.send(row)
            task = req['task'].strip()
            if not task:
                raise ValueError
            manager, group = models(req)
            context, _ = scene(name)
        except (OSError, ValueError, AttributeError, TypeError, KeyError, yaml.YAMLError):
            return self.send({'error': '请检查任务、模型配置和场景文件。远程地址须使用 HTTPS。'}, 400)
        with lock:
            if state['phase'] in ('manager', 'groups'):
                return self.send({'error': '已有翻译运行中，请稍后再试。'}, 409)
            revision = None
            parent = req.get('parent')
            if parent is not None:
                if (state['phase'] != 'done' or state['record'] != parent or not state['reviews']
                        or name != state.get('scene_file', DEFAULT_ID)):
                    return self.send({'error': '原任务已变化，请重新审核。'}, 409)
                row = state['reviews'][-1]
                if row['timestamp'] != req.get('review_id'):
                    return self.send({'error': '已有更新的审核，请重新保存。'}, 409)
                if row['target'] is not None:
                    revision = (dict(state), row['target'], row['revision'])
                    task = state['instruction']
                else:
                    task = row['revision']
            state.clear()
            state.update(phase='manager', scene_file=name, instruction=task, local_results=[], model=manager.model,
                         memory_enabled=req.get('memory') is True,
                         version=0, activity={}, started=time(), reviews=[], parent_record=parent,
                         review_id=req.get('review_id') if parent else None)
            Thread(target=execute, args=(task, context, manager, group, req.get('memory') is True, revision),
                   daemon=True).start()
        self.send({'started': True}, 202)


if __name__ == '__main__':
    restore_latest()
    ThreadingHTTPServer.allow_reuse_address = False
    with ThreadingHTTPServer(('127.0.0.1', 5173), Handler) as server:
        print('NL2dLTL  http://' + HOST + '  (Ctrl+C to stop)')
        server.serve_forever()
