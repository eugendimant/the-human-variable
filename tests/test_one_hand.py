"""One file to start, one window, one address: what happens when the black window is closed, the laptop restarts, someone double-clicks twice, a projector is plugged in or a link dies."""
import json, os, signal, subprocess, sys, threading, time, urllib.error, urllib.request
from pathlib import Path

import pytest

import shortlink as K
import start_cambridge as L; L.DIRECTORIES = ()

ROOT = Path(__file__).resolve().parents[1]
DRIVER = r'''
import pathlib, subprocess, sys, tempfile
tmp = pathlib.Path(sys.argv[1]); tempfile.tempdir = str(tmp); sys.path.insert(0, sys.argv[2])
import start_cambridge as L; L.DIRECTORIES = ()
stub = tmp / 'stub.py'
stub.write_text("import time, pathlib\nf = pathlib.Path(__file__).with_name('n'); n = int(f.read_text()) + 1 if f.exists() else 1; f.write_text(str(n))\nprint(f'https://tunnel-number-{n}.trycloudflare.com', flush=True)\nprint('INF Registered tunnel connection', flush=True)\ntime.sleep(300)\n")
real, ok, free, port = subprocess.Popen, L.get_ok, L.free_port, {}
def note(name, line):
    with open(tmp / name, 'a') as f: f.write(line + '\n')
def popen(cmd, *a, **k):
    p = real([sys.executable, str(stub)] if cmd[0] == 'STUB' else cmd, *a, **k); note('pids' if '--no-first-run' not in cmd else 'chrome', str(p.pid)); return p
L.subprocess.Popen = popen; L.cloudflared = lambda: 'STUB'; L.free_port = lambda s=int(sys.argv[3]): port.setdefault('p', free(s))
L.publish = lambda code, links: note('posted', code + ' ' + ' '.join(links)) or 'eugendimant.github.io/go'
L.findable = lambda u: True
L.get_ok = lambda u, t: ok(L.URL_RE.sub(f"http://127.0.0.1:{port['p']}", u), t)
L.webbrowser.open = lambda u: note('opened', u)
chrome = sys.argv[4]; L.find_chrome = lambda: chrome or None
L.find_deck = lambda root=None: tmp / 'Test_live.html'
L.main()
'''
DECK = """<!doctype html><meta charset=utf-8><title>deck</title><body style="background:#000;color:#fff"><h1 id=t></h1><script>
const P = Array.from({ length: 22 }, (_, i) => i), starts = [1,2,4,5,7,8,9,10,11,12,13,15,16,17,18,19,20,21,22]; let i = 0;
const go = n => { i = n; t.textContent = 'slide ' + (n + 1) }; go(0);
window.live = { go, P, starts, play() { }, rest() { }, busy: () => false, get i() { return i } };</script>"""


class Laptop:
    """The presenter's laptop: a temporary folder of its own, and a black window for each double-click."""
    def __init__(self, tmp, port, chrome='', flags=''): self.tmp, self.port, self.chrome, self.flags, self.runs = tmp, port, chrome, flags, []; (tmp / 'Test_live.html').write_text(DECK); (tmp / 'driver.py').write_text(DRIVER)

    def double_click(self):
        out = self.tmp / f'out{len(self.runs)}'
        p = subprocess.Popen([sys.executable, str(self.tmp / 'driver.py'), str(self.tmp), str(ROOT), str(self.port), self.chrome], stdin=subprocess.PIPE, stdout=out.open('w'), stderr=subprocess.STDOUT, text=True, env=dict(os.environ, THV_CHROME=self.flags, PYTHONUNBUFFERED='1'))
        self.runs.append((p, out)); return p, out

    def lines(self, name): f = self.tmp / name; return f.read_text().split('\n')[:-1] if f.exists() else []

    def seat(self): return json.loads(next(self.tmp.glob('thv_data_*/class.json')).read_text())

    def power_off(self):
        """The window is closed with its X, or the laptop loses power: nobody gets to tidy up. Chrome stays open, as it does on Windows."""
        for p, _ in self.runs:
            if p.poll() is None: p.kill(); p.wait()
        for pid in self.lines('pids'):
            try: os.kill(int(pid), signal.SIGKILL)
            except OSError: pass

    def end(self):
        self.power_off()
        for pid in self.lines('chrome'):
            try: os.kill(int(pid), signal.SIGTERM)
            except OSError: pass

    def ask(self, path='', data=None, key='', origin=''):
        s = self.seat(); h = {'Content-Type': 'application/json', 'X-Client-Id': 'pytest' + os.urandom(3).hex(), 'X-Instructor-Key': key and s['session']['secret']}
        q = urllib.request.Request(f"http://127.0.0.1:{s['port']}/api/rooms/{s['session']['code']}{path}", data=None if data is None else json.dumps(data).encode(), headers=h | ({'Origin': origin} if origin else {}))
        with urllib.request.urlopen(q, timeout=10) as r: return json.load(r), r.headers


def until(f, what, sec=40):
    end = time.time() + sec
    while time.time() < end:
        try:
            if x := f(): return x
        except (OSError, ValueError, StopIteration, KeyError): pass
        time.sleep(.2)
    pytest.fail(what)


def test_a_second_double_click_and_a_closed_window_never_cost_the_class(tmp_path):
    lap = Laptop(tmp_path, 8560); p, out = lap.double_click()
    try:
        until(lambda: 'READY' in out.read_text(), 'no READY'); code = lap.seat()['session']['code']; assert lap.lines('opened') and 'Spare' not in out.read_text()
        q, again = lap.double_click(); assert q.wait(25) == L.RUNNING and 'already running' in again.read_text()   # impatience: the second one only brings the show back
        until(lambda: len(lap.lines('opened')) == 2, 'the show did not come back'); assert p.poll() is None and lap.seat()['session']['code'] == code and len(list(tmp_path.glob('thv_data_*'))) == 1
        room = [lap.ask('/join', {})[0]['token'] for _ in range(5)]; lap.ask('/control', {'action': 'open', 'challenge': 'bz08'}, key='x'); lap.ask('/responses', {'token': room[0], 'challenge': 'bz08', 'answer': 90})
        lap.power_off(); p2, o2 = lap.double_click()   # at once, while the last sign of life is still fresh
        until(lambda: 'READY' in o2.read_text(), 'no READY after the closed window'); s, _ = lap.ask(key='x')
        assert f'{code} was interrupted' in o2.read_text() and lap.seat()['session']['code'] == code and (s['participants'], s['responses'], s['challenge'], s['phase']) == (5, 1, 'bz08', 'open') and lap.seat()['port'] == 8560
        until(lambda: lap.lines('posted')[-1] == f'{code} https://tunnel-number-3.trycloudflare.com', 'the new address is not behind the code')
        d, h = until(lambda: (lambda x: x[1].get('Access-Control-Allow-Origin') and x)(lap.ask(origin='https://tunnel-number-1.trycloudflare.com')), 'a page from the address before is not let in'); assert 'https://tunnel-number-3.trycloudflare.com' in d['links']
        # the results are out, pages and the closing question still follow: the class is still worth carrying on. With the closing page up it is over
        [lap.ask('/control', {'action': a}, key='x') for a in ('close', 'reveal', 'results')]; assert lap.ask(key='x')[0]['phase'] == 'results'; lap.power_off(); p3, o3 = lap.double_click(); until(lambda: 'READY' in o3.read_text(), 'no READY after the results')
        assert f'{code} was interrupted' in o3.read_text() and lap.seat()['session']['code'] == code and lap.ask(key='x')[0]['phase'] == 'results'
        folder = next(tmp_path.glob('thv_data_*')); assert not L.finished(folder); (folder / 'show.json').write_text(json.dumps({'code': code, 't': time.time() * 1000, 'at': 47, 'end': True})); assert L.finished(folder) and not L.carry_on(lap.seat()['port'], lap.seat(), folder)
        p3.stdin.write('quit\n'); p3.stdin.flush(); p3.wait(30); assert not list(tmp_path.glob('thv_data_*'))
    finally: lap.end()


def test_a_test_with_a_phone_or_a_rehearsal_is_not_carried_on(tmp_path):
    lap = Laptop(tmp_path, 8580); p, out = lap.double_click()
    try:
        until(lambda: 'READY' in out.read_text(), 'no READY'); code = lap.seat()['session']['code']; lap.ask('/join', {}); lap.power_off()
        p, o2 = lap.double_click(); until(lambda: 'READY' in o2.read_text(), 'no READY'); second = lap.seat()['session']['code']; assert second != code and 'interrupted' not in o2.read_text()
        p.stdin.write('rehearse\n'); p.stdin.flush(); until(lambda: lap.seat()['kind'] == 'Rehearsal' and lap.ask(key='x')[0]['participants'] > 5, 'no rehearsal'); lap.power_off()
        p, o3 = lap.double_click(); until(lambda: 'READY' in o3.read_text(), 'no READY'); newest = max(tmp_path.glob('thv_data_*/class.json'), key=lambda f: f.stat().st_mtime); assert json.loads(newest.read_text())['kind'] == 'Class' and 'interrupted' not in o3.read_text()
    finally: lap.end()


def test_the_show_goes_to_the_projector_and_comes_back_by_itself(tmp_path):
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as w:
        exe = w.chromium.executable_path
        if not Path(exe).exists() or os.name == 'nt': pytest.skip('Chromium unavailable')
        cdp = L.free_port(9340); lap = Laptop(tmp_path, 8590 - 40, exe, f'--no-sandbox --headless=new --remote-debugging-port={cdp} "--screen-info={{0,0 1440x900 label=laptop isInternal=1}}{{1440,0 1280x720 label=projector}}"')
        def look():
            b = w.chromium.connect_over_cdp(f'http://127.0.0.1:{cdp}', timeout=5000)
            try: return sorted([g.evaluate("[location.pathname, screenX, innerWidth > 300, !!document.fullscreenElement, window.show ? show.at : null]") for g in b.contexts[0].pages], key=lambda x: x[0]), b
            except pw.Error: return None, b
        def placed(at):
            def f():
                try: got, b = look()
                except pw.Error: return False
                b.close(); return got == [['/show', 1440, True, True, at], ['/show/desk', 0, True, False, None]]
            return f
        p, out = lap.double_click()
        try:
            until(placed(0), 'the show is not on the projector with the private screen on the laptop')
            for _ in range(5): lap.ask('/join', {})
            _, b = look(); g = next(x for x in b.contexts[0].pages if x.url.endswith('/show')); g.keyboard.press('PageDown'); g.wait_for_timeout(900); g.keyboard.press('PageDown'); g.wait_for_timeout(900); at = g.evaluate('show.at'); b.close(); assert at == 2
            time.sleep(6); lap.power_off(); assert lap.lines('chrome')   # Chrome keeps standing there
            p2, o2 = lap.double_click(); until(lambda: 'READY' in o2.read_text(), 'no READY'); until(placed(2), 'not one show at its place after the closed window')
            time.sleep(5); n = len(lap.lines('chrome'))   # Enter closes it and opens it again
            p2.stdin.write('\n'); p2.stdin.flush(); until(lambda: len(lap.lines('chrome')) == n + 1, 'Enter did nothing'); until(placed(2), 'Enter did not bring the show back')
            time.sleep(6); os.kill(int(lap.lines('chrome')[-1]), signal.SIGTERM); until(lambda: 'opens again' in o2.read_text(), 'a closed show did not open again'); until(placed(2), 'the show came back elsewhere')
            p2.stdin.write('quit\n'); p2.stdin.flush(); p2.wait(30)
        finally: lap.end()


def test_a_laptop_finds_the_restarted_class_by_itself(tmp_path):
    """Both addresses are dead because the presenter's laptop was restarted. The page looks under the class code, changes over and stays the same person."""
    pw = pytest.importorskip('playwright.sync_api')
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'c.sqlite3'); app.LIMIT = app.Limiter(); srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    s = app.STORE.create('x', 'cambridge-emba-2027'); old, new = 'https://old-one.trycloudflare.com', 'https://new-one.trycloudflare.com'; base = f'http://127.0.0.1:{srv.server_address[1]}'; down = []; csp = app.CSP
    app.CSP = csp.replace("connect-src 'self'", "connect-src 'self' https://*.trycloudflare.com https://ntfy.sh"); app.set_links({'all': [old], 'past': [old], 'public': old, 'code': s['code']})
    try:
        with pw.sync_playwright() as w:
            try: b = w.chromium.launch()
            except Exception as e: pytest.skip(f'Chromium unavailable: {e}')
            c = b.new_context(viewport={'width': 1280, 'height': 700}); seen = []
            c.route(old + '/**', lambda r: r.abort() if down else r.fulfill(response=r.fetch(url=r.request.url.replace(old, base))))
            c.route(new + '/**', lambda r: seen.append(r.request.url) or r.fulfill(response=r.fetch(url=r.request.url.replace(new, base))))
            c.route('https://ntfy.sh/**', lambda r: r.fulfill(headers={'Access-Control-Allow-Origin': '*'}, body='\n'.join(json.dumps({'message': m}) for m in [K.seal(s['code'], ['old-one.trycloudflare.com']), K.seal(s['code'], ['new-one.trycloudflare.com']), 'junk', K.seal('XXXXX', ['forged-one.trycloudflare.com'])]) + '\n') if K.keys(s['code'])[0] in r.request.url else r.abort())
            g = c.new_page(); g.goto(f"{old}/?room={s['code']}&edition=cambridge"); g.wait_for_selector('.room-wait'); g.wait_for_timeout(2500)
            down.append(1); app.set_links({'all': [new], 'past': [new, old], 'public': new, 'code': s['code']}); app.STORE.control(s['code'], s['secret'], 'open', 'bz08')
            g.wait_for_selector('#lock-btn', timeout=60000); assert seen and app.STORE.state(s['code'], True)['participants'] == 1
            g.keyboard.press('1'); g.eval_on_selector('#fc', "e => { e.value = 80; e.dispatchEvent(new Event('input', { bubbles: true })) }"); g.click('#lock-btn'); g.wait_for_selector('text=Your answer is in'); assert app.STORE.state(s['code'], True)['responses'] == 1
            app.STORE.control(s['code'], s['secret'], 'reveal'); g.wait_for_selector('.gap-caption'); assert not g.locator('.gap-caption a').count(); b.close()   # the source is plain text during the class
    finally: app.CSP = csp; app.set_links({}); srv.shutdown()


def test_a_full_room_does_not_lock_itself_out_of_the_board(tmp_path):
    """The board allows a campus 60 requests, then one every five seconds, and 30 open lines. Each laptop asks once, keeps the line open and hears the new address
    the moment it exists. A laptop that finds the lines taken asks again later, with an ordinary request."""
    pw = pytest.importorskip('playwright.sync_api')
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'c.sqlite3'); app.LIMIT = app.Limiter(); srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    s = app.STORE.create('x', 'cambridge-emba-2027'); old, new = 'https://old-one.trycloudflare.com', 'https://new-one.trycloudflare.com'; base = f'http://127.0.0.1:{srv.server_address[1]}'; down, asked, there = [], [], threading.Event(); csp = app.CSP
    line = lambda h: (json.dumps({'event': 'message', 'message': K.seal(s['code'], [h])}) + '\n').encode()
    class Board(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            who = self.path.split('/')[1]; asked.append((who, 'poll=1' in self.path)); full = who == 'b' and 'poll=1' not in self.path
            self.send_response(429 if full else 200); self.send_header('Access-Control-Allow-Origin', '*'); self.send_header('Connection', 'close'); self.end_headers()
            if full: return
            try:
                self.wfile.write(b'{"event":"open"}\n' + line('old-one.trycloudflare.com')); self.wfile.flush()
                if there.wait(0 if 'poll=1' in self.path else 60): self.wfile.write(line('new-one.trycloudflare.com')); self.wfile.flush()
                if 'poll=1' not in self.path: time.sleep(20)   # the line stays open
            except OSError: pass
    board = ThreadingHTTPServer(('127.0.0.1', 0), Board); board.daemon_threads = True; threading.Thread(target=board.serve_forever, daemon=True).start(); at = f'http://127.0.0.1:{board.server_address[1]}'
    app.CSP = csp.replace("connect-src 'self'", "connect-src 'self' https://*.trycloudflare.com " + at); app.set_links({'all': [old], 'past': [old], 'public': old, 'code': s['code']})
    try:
        with pw.sync_playwright() as w:
            try: b = w.chromium.launch(args=['--disable-features=LocalNetworkAccessChecks,PrivateNetworkAccessSendPreflights,BlockInsecurePrivateNetworkRequests'])
            except Exception as e: pytest.skip(f'Chromium unavailable: {e}')
            room = []
            for who in 'ab':
                c = b.new_context(viewport={'width': 1280, 'height': 700}); c.add_init_script(f"Math.random = () => 0; const f = window.fetch; window.fetch = (u, o) => f(String(u).replace('https://ntfy.sh/', '{at}/{who}/'), o)")
                c.route(old + '/**', lambda r: r.abort() if down else r.fulfill(response=r.fetch(url=r.request.url.replace(old, base)))); c.route(new + '/**', lambda r: r.fulfill(response=r.fetch(url=r.request.url.replace(new, base))) if there.is_set() else r.abort())
                g = c.new_page(); g.goto(f"{old}/?room={s['code']}&edition=cambridge"); g.wait_for_selector('.room-wait'); room.append(g)
            room[0].wait_for_timeout(2500); down.append(1); app.set_links({'all': [new], 'past': [new, old], 'public': new, 'code': s['code']}); app.STORE.control(s['code'], s['secret'], 'open', 'bz08')
            room[0].wait_for_timeout(15000); assert sorted(x[0] for x in asked) == ['a', 'b'], asked
            there.set(); t = time.time(); room[0].wait_for_selector('#lock-btn', timeout=9000); took = time.time() - t; assert took < 4, took
            room[1].wait_for_selector('#lock-btn', timeout=45000); assert sorted(asked) == [('a', False), ('b', False), ('b', True)], asked
            assert app.STORE.state(s['code'], True)['participants'] == 2; b.close()
    finally: app.CSP = csp; app.set_links({}); srv.shutdown(); board.shutdown()
