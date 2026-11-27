import importlib.util
import json
from pathlib import Path
import threading
import time
import unittest
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer

spec = importlib.util.spec_from_file_location('notifier', Path(__file__).parents[1]/'windows'/'notifier.py')
n = importlib.util.module_from_spec(spec)
spec.loader.exec_module(n)

def snap(*names, scope='doc1', title='chat1'):
    return dict(ok=True, window=12, scope=scope, title_hash=title,
                buttons=[dict(name=x,id='',enabled=True) for x in names])

class StateTests(unittest.TestCase):
    def test_start_running_ended(self):
        d=n.Detector()
        self.assertEqual(d.step(snap('Stop generating'))[0], 'started')
        self.assertEqual(d.step(snap('Stop generating'))[0], 'running')
        self.assertEqual(d.step(snap('Send message'))[0], 'unknown')
        self.assertEqual(d.step(snap('Send message'))[0], 'ended')
        self.assertEqual(d.step(snap('Send message'))[0], 'ended')

    def test_no_completion_from_idle(self):
        d=n.Detector()
        for _ in range(4): self.assertEqual(d.step(snap('Send message'))[0], 'idle')

    def test_missing_window_resets(self):
        d=n.Detector(); d.step(snap('停止生成'))
        self.assertEqual(d.step({'ok':False,'reason':'timeout'})[0], 'unknown')
        self.assertEqual(d.step(snap('发送消息'))[0], 'idle')

    def test_switch_title_resets(self):
        d=n.Detector(); d.step(snap('Stop generating'))
        self.assertEqual(d.step(snap('Send message',title='chat2'))[0], 'idle')

    def test_switch_document_resets(self):
        d=n.Detector(); d.step(snap('Stop generating'))
        self.assertEqual(d.step(snap('Send message',scope='doc2'))[0], 'idle')

    def test_missing_document(self):
        self.assertEqual(n.Detector().step(snap('Stop generating',scope=''))[0], 'unknown')

    def test_unknown_work_does_not_guess(self):
        d=n.Detector()
        self.assertEqual(d.step(snap('Allow', 'Complete', 'Running'))[0], 'unknown')

    def test_calibrated_work(self):
        d=n.Detector([dict(id='approval',name='批准此操作',state='waiting'),
                      dict(id='task-result',name='任务已完成',state='completed')])
        s=snap(); s['buttons']=[dict(id='approval',name='批准此操作',enabled=True)]
        self.assertEqual(d.step(s)[0], 'waiting')
        s['buttons']=[dict(id='task-result',name='任务已完成',enabled=True)]
        self.assertEqual(d.step(s)[0], 'completed')

    def test_disabled_buttons_ignored(self):
        s=snap('Stop generating'); s['buttons'][0]['enabled']=False
        self.assertEqual(n.Detector().step(s)[0], 'unknown')

    def test_multiple_stop_controls(self):
        self.assertEqual(n.Detector().step(snap('Stop generating','停止生成'))[0], 'unknown')

    def test_conflicting_signals(self):
        d=n.Detector([dict(id='done',name='任务已完成',state='completed')])
        s=snap('Stop generating'); s['buttons'].append(dict(id='done',name='任务已完成',enabled=True))
        self.assertEqual(d.step(s)[0], 'unknown')

    def test_reappearing_stop_cancels_end_confirmation(self):
        d=n.Detector(); d.step(snap('Stop generating')); d.step(snap('Send message'))
        self.assertEqual(d.step(snap('Stop generating'))[0], 'running')
        self.assertEqual(d.step(snap('Send message'))[0], 'unknown')

class TransportTests(unittest.TestCase):
    def setUp(self):
        self.store=n.Store(); self.store.put('running','fixture')
        self.server=ThreadingHTTPServer(('127.0.0.1',0), n.handler(self.store,'a'*43))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
        self.url=f'http://127.0.0.1:{self.server.server_port}/v1/status'
    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()
    def request(self,key='a'*43):
        return urllib.request.urlopen(urllib.request.Request(self.url,headers={'Authorization':'Bearer '+key}),timeout=2)
    def test_authentication(self):
        with self.assertRaises(urllib.error.HTTPError) as e:self.request('wrong')
        self.assertEqual(e.exception.code,401)
    def test_status_schema_no_percentage(self):
        with self.request() as r:
            self.assertEqual(r.headers['Cache-Control'],'no-store')
            j=json.load(r)
        self.assertIsNone(j['progress']); self.assertEqual(j['state'],'running')
        self.assertNotIn('buttons',j); self.assertNotIn('token',j)
    def test_stale_becomes_unknown(self):
        self.store.data['observed_at']=time.time()-13
        with self.request() as r:self.assertEqual(json.load(r)['state'],'unknown')

if __name__ == '__main__': unittest.main(verbosity=2)
