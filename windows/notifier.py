"""Python 3.10+, stdlib only. UIA worker is isolated and killed on timeout."""
import argparse
import hmac
import json
import os
from pathlib import Path
import secrets
import subprocess
import threading
import time
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = Path(__file__).resolve().parent
LABELS = {'unknown': '状态未知', 'started': '检测到开始', 'running': '进行中',
          'waiting': '等待操作', 'completed': '明确完成', 'ended': '输出已结束（完成/中断未区分）',
          'idle': '就绪（未观测到任务）'}
STOP = {'Stop generating', 'Stop streaming', '停止生成', '停止流式传输'}
SEND = {'Send prompt', 'Send message', '发送消息', '发送提示', '发送'}

class Detector:
    def __init__(self, rules=None):
        self.rules = rules or []
        self.scope = None
        self.active = False
        self.stable = 0
        self.ended = False
        self.transient_errors = 0

    def reset(self):
        self.active = False
        self.stable = 0
        self.ended = False

    def step(self, snap):
        if not snap.get('ok'):
            self.stable = 0
            if self.active and snap.get('reason') == 'COMException' and self.transient_errors == 0:
                self.transient_errors += 1
                return 'unknown', '界面暂时无法读取，等待下一次采样'
            self.reset()
            self.scope = None
            self.transient_errors = 0
            return 'unknown', snap.get('reason', 'UIA unavailable')
        self.transient_errors = 0
        scope = (snap.get('window'), snap.get('scope'), snap.get('title_hash'))
        if not scope[1]:
            self.reset()
            return 'unknown', 'UIA 未提供文档范围'
        if scope != self.scope:
            self.reset()
            self.scope = scope
        visible_buttons = snap.get('buttons', [])
        buttons = [b for b in visible_buttons if b.get('enabled')]
        names = {b.get('name') for b in buttons}
        send_visible = any(b.get('name') in SEND for b in visible_buttons)
        stop_names = STOP
        observed_modes = {'切换模式，当前模式：Codex', '切换模式，当前模式：ChatGPT'}
        if names & observed_modes and {'添加文件等内容', '听写'} <= names:
            stop_names = STOP | {'停止'}
            send_visible = send_visible or {'听写', '开启语音聊天'} <= names
        stop_count = sum(b.get('name') in stop_names for b in buttons)
        if stop_count > 1:
            self.reset()
            return 'unknown', '多个生成控件，无法确定任务范围'
        # Work selectors must be calibrated to a specific status control, not generic text.
        signals = set()
        for rule in self.rules:
            if rule.get('id') and rule.get('name') and any(
                b.get('id') == rule['id'] and b.get('name') == rule['name'] for b in buttons
            ):
                signals.add(rule['state'])
        if stop_count:
            signals.add('running')
        if len(signals) > 1:
            self.reset()
            return 'unknown', '控件信号冲突'
        if signals:
            signal = next(iter(signals))
            self.stable = 0
            self.ended = False
            if signal == 'running':
                started = not self.active
                self.active = True
                return ('started' if started else 'running'), '可见启用的生成/任务控件'
            if signal == 'waiting':
                self.active = False
                return 'waiting', '匹配已校准的等待操作控件'
            self.reset()
            return 'completed', '匹配已校准的明确完成控件'
        if self.active and send_visible:
            self.stable += 1
            if self.stable >= 2:
                self.active = False
                self.ended = True
                return 'ended', '停止控件消失，输入区控件连续两次恢复；无法区分完成与中断'
            return 'unknown', '生成控件消失，等待稳定确认'
        self.stable = 0
        if self.ended:
            return 'ended', '此对话上次观测到的输出已结束；任务成功与否无法判断'
        if self.active:
            return 'unknown', '任务控件不可见；不推断已完成'
        if names & SEND:
            return 'idle', '发送控件可用；没有观测到当前任务'
        return 'unknown', '没有匹配的状态控件；Work 可能需要校准'

def observe(window=0):
    try:
        native = BASE / 'observer-native' / 'Observer.exe'
        command = [str(native), str(window)] if native.is_file() else [
            'powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
            '-File', str(BASE / 'observe.ps1'), '-WindowId', str(window)]
        result = subprocess.run(
            command,
            capture_output=True, timeout=8, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return json.loads(result.stdout.decode('utf-8-sig').strip())
    except Exception as exc:
        return {'ok': False, 'reason': type(exc).__name__}

def load_rules(path):
    rules = json.loads(Path(path).read_text('utf-8')).get('rules', []) if path else []
    for r in rules:
        if r.get('state') not in {'running', 'waiting', 'completed'} or not r.get('id') or not r.get('name'):
            raise ValueError('Every rule needs non-empty id, name and running/waiting/completed state')
    return rules

class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.data = {}
    def put(self, state, reason):
        with self.lock:
            self.data = dict(version='0.3', state=state, label=LABELS[state], reason=reason,
                             observed_at=time.time(), progress=None)
    def get(self):
        with self.lock:
            result = dict(self.data)
        if time.time() - result.get('observed_at', 0) > 12:
            result.update(state='unknown', label=LABELS['unknown'], reason='Windows 采样已过期')
        return result

def handler(store, token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # Never log tokens, URLs, or UI content.
        def do_GET(self):
            if self.path != '/v1/status':
                self.send_error(404); return
            if not hmac.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + token):
                self.send_error(401); return
            payload = json.dumps(store.get(), ensure_ascii=False).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
    return Handler

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--bind', default='127.0.0.1')
    p.add_argument('--port', type=int, default=8765)
    p.add_argument('--window', type=int, default=0)
    p.add_argument('--rules')
    p.add_argument('--diagnose', action='store_true')
    p.add_argument('--demo', action='store_true')
    p.add_argument('--rotate-key', action='store_true', help='Replace the pairing key before starting')
    args = p.parse_args()
    if args.diagnose:
        print(json.dumps(observe(args.window), ensure_ascii=False, indent=2)); return
    token_file = BASE / '.pairing-token'
    if args.rotate_key or not token_file.exists():
        with tempfile.NamedTemporaryFile(mode='w', encoding='ascii', dir=BASE, delete=False) as pending:
            pending.write(secrets.token_urlsafe(32))
        pending_path = Path(pending.name)
        try:
            os.replace(pending_path, token_file)
        finally:
            pending_path.unlink(missing_ok=True)
    token = token_file.read_text('ascii').strip()
    if len(token) < 32:
        raise ValueError('Invalid pairing token; delete .pairing-token and restart')
    detector, store = Detector(load_rules(args.rules)), Store()
    store.put('unknown', '等待第一次采样')
    stop = threading.Event()
    def poll():
        states = ['idle', 'started', 'running', 'waiting', 'completed', 'unknown']
        i = 0
        while not stop.is_set():
            if args.demo:
                state, reason = states[(i // 3) % len(states)], '演示数据，不是真实 ChatGPT 状态'
                i += 1
            else:
                state, reason = detector.step(observe(args.window))
            store.put(state, reason)
            print(time.strftime('%H:%M:%S'), LABELS[state], reason, flush=True)
            stop.wait(2)
    server = ThreadingHTTPServer((args.bind, args.port), handler(store, token))
    server.daemon_threads = True
    threading.Thread(target=poll, daemon=True).start()
    print(f'监听 {args.bind}:{args.port}; 手机设置地址 http://电脑局域网IP:{args.port}')
    print('配对密钥:', token)
    print('演示模式' if args.demo else '真实 UIA 模式（只读）')
    try:
        server.serve_forever(poll_interval=.5)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set(); server.server_close()

if __name__ == '__main__':
    main()
