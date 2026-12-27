"""start_cambridge.py: the one-click launcher for the Cambridge class (server + free Cloudflare quick tunnel).
The real tunnel needs Cloudflare's network; here a stub cloudflared prints the same lines and the browser
routes the public https address to the local server, so the hand-off and the join banner are tested end to end."""
import base64, json, re, socket, subprocess, sys, threading, time, urllib.error, urllib.request
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import start_cambridge as L
import shortlink as K
BOOKS, L.DIRECTORIES = L.DIRECTORIES, ()   # the tests ask nobody outside

L_SHORT = K.SHORT


@pytest.fixture(autouse=True)
def own_temporary_folder(tmp_path, monkeypatch):
    """A launch looks there for a class that runs already, so tests that run side by side must not see each other."""
    monkeypatch.setattr(L.tempfile, 'tempdir', str(tmp_path))

PUBLIC = 'https://brave-lemon-quiet-river.trycloudflare.com'
BANNER = ['2026-12-19T14:34:37Z INF Requesting new quick Tunnel on trycloudflare.com...',
          '2026-12-19T14:34:37Z INF Post "https://api.trycloudflare.com/tunnel"',
          '2026-12-19T14:34:38Z INF +--------------------------------------------------------------------------------------------+',
          '2026-12-19T14:34:38Z INF |  Your quick Tunnel has been created! Visit it at (it may take some time to be reachable):  |',
          f'2026-12-19T14:34:38Z INF |  {PUBLIC}                                         |']


def test_tunnel_url_is_read_from_cloudflared_output():
    assert L.tunnel_url(iter(BANNER)) == PUBLIC


def test_no_tunnel_url_stops_with_a_plain_message():
    with pytest.raises(SystemExit) as e: L.tunnel_url(iter(['failed to request quick Tunnel: no such host']))
    assert 'did not give a public link' in str(e.value) and 'no such host' in str(e.value)


def test_a_silent_cloudflared_times_out_with_a_plain_message():
    """Round 2 review M6: readline blocks, so the timeout must not depend on a line arriving."""
    def silent():
        yield 'starting'
        time.sleep(30); yield 'never'
    t0 = time.time()
    with pytest.raises(SystemExit) as e: L.tunnel_url(silent(), timeout=1)
    assert time.time() - t0 < 5 and 'did not answer in 1 seconds' in str(e.value)


def test_bat_runs_python_to_find_it_and_needs_the_unzipped_folder():
    """Round 2 review M7: the Microsoft Store stub passes 'where python', so the .bat runs python --version instead."""
    bat = (ROOT / 'start_cambridge.bat').read_bytes().decode()
    assert '\r\n' in bat and 'where python' not in bat and 'python --version' in bat and 'py -3 --version' in bat
    assert 'Extract All' in bat and '3.10' in bat and 'Add python.exe to PATH' in bat


def test_console_link_carries_the_session_in_the_fragment_only():
    s = {'code': 'AB2CD', 'secret': 'k' * 32, 'title': 'Cambridge Judge EMBA', 'preset': L.PRESET}
    link = L.console_link(PUBLIC, s)
    assert link.startswith(PUBLIC + '/classroom#launch=') and '?' not in link
    blob = link.split('#launch=')[1]
    assert json.loads(base64.urlsafe_b64decode(blob + '=' * (-len(blob) % 4))) == s


def test_windows_downloads_the_official_exe(monkeypatch):
    monkeypatch.setattr(L.platform, 'system', lambda: 'Windows')
    assert L.RELEASE + L.asset_name() == 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe'


def test_passcode_is_not_in_the_repository():
    src = (ROOT / 'start_cambridge.py').read_text()
    assert 'secrets.token_urlsafe' in src and 'THV_INSTRUCTOR_PASSCODE=passcode' in src
    assert '.cloudflared/' in (ROOT / '.gitignore').read_text()


def test_launch_opens_the_console_with_the_room_and_the_public_join_link(tmp_path, monkeypatch):
    pw = pytest.importorskip('playwright.sync_api')
    stub = tmp_path / 'cloudflared_stub.py'
    stub.write_text('import sys, time\n' + ''.join(f'print({line!r}, flush=True)\n' for line in BANNER) + 'time.sleep(600)\n')
    monkeypatch.setenv('THV_DATA_DIR', str(tmp_path))
    port, opened, procs = {}, [], []
    real_free, real_ok, real_popen = L.free_port, L.get_ok, subprocess.Popen

    def popen(cmd, *a, **k):
        if cmd[0] == 'STUB': cmd = [sys.executable, str(stub)] + cmd[1:]
        p = real_popen(cmd, *a, **k); procs.append(p); return p
    monkeypatch.setattr(L, 'free_port', lambda: port.setdefault('p', real_free(8600)))
    monkeypatch.setattr(L, 'cloudflared', lambda: 'STUB')
    monkeypatch.setattr(L, 'publish', lambda *a, **k: '')   # no real message board in the test run
    monkeypatch.setattr(L.subprocess, 'Popen', popen)
    monkeypatch.setattr(L, 'findable', lambda url: True); monkeypatch.setattr(L, 'get_ok', lambda url, t: real_ok(url.replace(PUBLIC, f'http://127.0.0.1:{port["p"]}'), t))
    monkeypatch.setattr(L, 'find_chrome', lambda: None)   # the test run opens nothing on this computer
    monkeypatch.setattr(L.webbrowser, 'open', lambda u: opened.append(u) or True)
    threading.Thread(target=L.main, daemon=True).start()
    try:
        for _ in range(60):
            if opened: break
            time.sleep(0.5)
        assert opened and opened[0].startswith(PUBLIC + '/classroom#launch=')
        assert procs[1].args[-3:] == ['--no-autoupdate', '--url', f'http://127.0.0.1:{port["p"]}'] and procs[1].args[-4] == 'tunnel'
        local = f'http://127.0.0.1:{port["p"]}'
        with pw.sync_playwright() as p:
            try: b = p.chromium.launch()
            except Exception as e: pytest.skip(f'Chromium unavailable: {e}')
            ctx = b.new_context(viewport={'width': 1280, 'height': 720})
            ctx.route(PUBLIC + '/**', lambda r: r.fulfill(response=r.fetch(url=r.request.url.replace(PUBLIC, local))))
            pg = ctx.new_page(); pg.goto(opened[0]); pg.wait_for_selector('.join-url')
            assert pg.url == PUBLIC + '/classroom'   # the instructor key leaves the address bar
            code = pg.inner_text('.join-code').strip()
            assert pg.inner_text('.join-url').replace('\n', '') == PUBLIC[8:]   # the bare address leads into the class
            pg.click('[data-act=projector]:not(.proj-exit)')
            assert pg.eval_on_selector('.join-url > span', 'e => e.getClientRects().length') == 1   # the address stands on one line
            st = ctx.new_page(); st.goto(f'{PUBLIC}/?room={code}&edition=cambridge')
            st.wait_for_selector('text=You are in')
            pg.reload(); pg.wait_for_selector('.join-code')
            assert pg.inner_text('.join-code').strip() == code
            b.close()
        req = urllib.request.Request(local + '/api/rooms', method='POST', headers={'Content-Type': 'application/json'}, data=b'{"title":"x"}')
        with pytest.raises(urllib.error.HTTPError) as e: urllib.request.urlopen(req)
        assert e.value.code == 403   # the launch passcode guards new sessions
    finally:
        L.STOP.set()
        for p in list(procs): p.terminate()


class _Resp:
    def __init__(self, body='', status=200, url=''): self.body, self.status, self.url = body, status, url
    def read(self, n=None): return self.body.encode()[:n]
    def geturl(self): return self.url
    def __enter__(self): return self
    def __exit__(self, *a): return False


GO = (ROOT / 'launcher' / 'go.html').read_text(encoding='utf-8')


class Board:
    """A stand-in for the message board and the page: it keeps what is posted and hands it back."""
    def __init__(self, page=GO, lose=False, slow=0): self.kept, self.page, self.lose, self.slow = {}, page, lose, slow
    def __call__(self, q, timeout=0):
        u = q if isinstance(q, str) else q.full_url
        if 'github.io' in u: return _Resp(self.page)
        topic = u.split('ntfy.sh/')[1].split('/')[0]
        if not isinstance(q, str): self.lose or self.kept.setdefault(topic, []).append(json.dumps({'message': q.data.decode()})); return _Resp('{}')
        self.slow -= 1; return _Resp('' if self.slow >= 0 else '\n'.join(self.kept.get(topic, [])))


def test_the_short_address_is_the_same_in_every_class_and_the_code_finds_the_way():
    b = Board(); assert K.publish('AB2CD', [PUBLIC], b) == 'eugendimant.github.io/go' and K.look('AB2CD', b) == [PUBLIC[8:]] and K.look('ab2cd', b) == [PUBLIC[8:]]
    two = 'https://second-way-in.trycloudflare.com'; K.publish('AB2CD', [two, PUBLIC], b); assert K.look('AB2CD', b) == [two[8:], PUBLIC[8:]]   # the newest message counts
    old = Board(page=GO.replace(K.TWO, '')); assert K.TWO in GO and K.publish('AB2CD', [two, PUBLIC], old) == K.SHORT and K.look('AB2CD', old) == [two[8:]]   # an older page takes whichever answers first, so it gets one
    assert K.look('ZZZZZ', b) == [] and PUBLIC[8:] not in str(b.kept) and 'AB2CD' not in str(b.kept)   # nobody reads the address or the code on the board


def test_the_board_may_need_a_moment():
    """On the real board a new message can be read after a second or so, seen on the Windows run of 24 December."""
    assert K.publish('AB2CD', [PUBLIC], Board(slow=3), 0) == K.SHORT


def test_a_forged_or_broken_message_is_ignored():
    b = Board(); K.publish('AB2CD', [PUBLIC], b); t = K.keys('AB2CD')[0]
    b.kept[t] += [json.dumps({'message': m}) for m in ('junk', '', K.seal('ZZZZZ', ['x-y.trycloudflare.com']), K.seal('AB2CD', ['evil.example.com']))] + ['not json', '[]']
    assert K.look('AB2CD', b) == [PUBLIC[8:]]


def test_a_short_address_that_does_not_work_is_never_shown():
    def refuses(q, timeout=0): raise OSError('refused')
    assert K.publish('AB2CD', [PUBLIC], refuses) == '' and K.publish('AB2CD', [PUBLIC], Board(lose=True), 0) == ''
    assert K.publish('AB2CD', [PUBLIC], Board(page='404')) == '' and K.publish('AB2CD', ['https://example.com'], Board()) == '' and K.publish('AB2CD', [], Board()) == ''


def test_the_page_opens_the_class_with_the_code(tmp_path):
    """launcher/go.html and shortlink.py meet: a wrong code says so, a dead address is passed over, five letters lead into the class, on a laptop and on a phone."""
    pw = pytest.importorskip('playwright.sync_api'); b = Board(); K.publish('YW4B9', ['https://dead-one.trycloudflare.com', PUBLIC], b); K.publish('YW4B9', ['https://dead-one.trycloudflare.com', PUBLIC], b)
    b.kept[K.keys('YW4B9')[0]].append(json.dumps({'message': K.seal('YW4B9', ['evil.example.com'])}))
    with pw.sync_playwright() as p:
        br = p.chromium.launch()
        for w, h in ((1440, 760), (390, 780)):
            pg = br.new_page(viewport={'width': w, 'height': h}); errors = []; pg.on('pageerror', lambda e: errors.append(str(e)))
            def route(r):
                u = r.request.url; head = {'access-control-allow-origin': '*'}
                if 'github.io' in u: return r.fulfill(body=GO, content_type='text/html')
                if 'ntfy.sh' in u: return r.fulfill(body=b(u).body, headers=head)
                if 'dead-one' in u: return r.abort()
                return r.fulfill(body='<h1>class</h1>', content_type='text/html', headers=head)
            pg.route('**/*', route); pg.goto('https://eugendimant.github.io/go/')
            assert pg.evaluate('document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight')
            pg.keyboard.type('zzzzz'); pg.wait_for_function("document.querySelector('p').textContent.startsWith('No class')", timeout=9000)
            pg.keyboard.type('yw4b9'); pg.wait_for_url(PUBLIC + '/?room=YW4B9*', timeout=15000); assert not errors; pg.close()
        br.close()
    assert K.MARK in GO and 'eugendimant.github.io' in GO and '\u2014' not in GO


def test_the_page_keeps_to_the_first_address_and_to_the_one_this_laptop_had():
    """Two addresses, both alive: always the first, because a closed tab, opened again, must be the same person. Dead first address: the second at once. Silent first address: the second after a moment, and from then on always that one."""
    pw = pytest.importorskip('playwright.sync_api'); one, two = PUBLIC, 'https://second-way-in.trycloudflare.com'; b, bad = Board(), {'how': 'fine'}; K.publish('YW4B9', [one, two], b)
    with pw.sync_playwright() as p:
        br = p.chromium.launch()
        def route(r):
            u = r.request.url; head = {'access-control-allow-origin': '*'}
            if 'github.io' in u: return r.fulfill(body=GO, content_type='text/html')
            if 'ntfy.sh' in u: return r.fulfill(body=b(u).body, headers=head)
            if u.startswith(one) and bad['how'] == 'dead': return r.abort('namenotresolved')
            if u.startswith(one) and bad['how'] == 'silent': return None
            return r.fulfill(body='<h1>class</h1>', content_type='text/html', headers=head)
        for how, want, again in (('fine', one, one), ('dead', two, two), ('silent', two, two)):
            c = br.new_context(); c.route('**/*', route)
            for state, url in ((how, want), ('fine', again)):   # the second time everything is well again
                bad['how'] = state; pg = c.new_page(); t = time.time(); pg.goto('https://eugendimant.github.io/go/#YW4B9'); pg.wait_for_url(url + '/?room=YW4B9*', timeout=9000); assert time.time() - t < 6, how; pg.close()
            c.close()
        br.close()


def test_a_new_address_is_asked_for_here_only_once_the_public_directories_know_it(monkeypatch):
    """26 Dec 2026, two of 36 Windows computers: Safari's engine could not resolve the first address, because it had been asked for before it existed. An early question is what must not happen."""
    log, public = [], iter([False, False, True]); monkeypatch.setattr(L.time, 'sleep', lambda s: None)
    monkeypatch.setattr(L, 'listed', lambda h: log.append('public') or next(public)); monkeypatch.setattr(L.socket, 'getaddrinfo', lambda *a: log.append('here') or [1])
    assert L.findable(PUBLIC) and log == ['public'] * 3 + ['here']
    def unknown(*a): raise socket.gaierror('no such host')
    monkeypatch.setattr(L, 'listed', lambda h: True); monkeypatch.setattr(L.socket, 'getaddrinfo', unknown); assert not L.findable(PUBLIC)   # this network missed it: another address takes its place
    monkeypatch.setattr(L, 'listed', lambda h: None); monkeypatch.setattr(L.socket, 'getaddrinfo', lambda *a: [1]); assert L.findable(PUBLIC)   # no directory can be asked: a pause must do
    monkeypatch.setattr(L, 'listed', lambda h: False); assert not L.findable(PUBLIC, patience=-1)


def test_the_public_directories_must_agree(monkeypatch):
    monkeypatch.setattr(L, 'DIRECTORIES', BOOKS); assert len(BOOKS) == 2
    ask = lambda *said: (lambda q, timeout, it=iter(said): next(it))
    assert L.listed('x', ask(_Resp('{"Status":0,"Answer":[{"data":"104.16.230.132"}]}'), _Resp('{"Status":0,"Answer":[{"data":"104.16.230.132"}]}'))) is True
    assert L.listed('x', ask(_Resp('{"Status":3}'), _Resp('{"Status":0,"Answer":[{}]}'))) is False
    def refuses(q, timeout): raise OSError('refused')
    assert L.listed('x', refuses) is None and L.listed('x', ask(_Resp('<html>blocked</html>'), _Resp('<html>blocked</html>'))) is None


def test_quick_edit_is_cleared_only_on_windows_and_never_raises(monkeypatch):
    monkeypatch.setattr(L.os, 'name', 'posix'); L.disable_quick_edit()   # off Windows: nothing happens
    src = (ROOT / 'start_cambridge.py').read_text()
    assert 'GetConsoleMode' in src and 'SetConsoleMode' in src and '~0x0040' in src and 'disable_quick_edit()' in src.split('def main')[1]


def test_console_shows_the_short_address_when_the_launcher_supplies_one():
    src = (ROOT / 'src' / 'classroom.js').read_text()
    assert 'S.short ?' in src and 'S.short' in src


def test_without_a_short_link_the_bare_address_is_the_way_in():
    """When the short address does not answer, the room types the address of the public link and nothing behind it."""
    bare = PUBLIC[len('https://'):]
    assert L.join_lines(PUBLIC, 'AB2CD', '')[0] == f'  Join link:   {bare}'
    assert L.join_lines(PUBLIC, 'AB2CD', K.SHORT) == ['  Join at:     eugendimant.github.io/go   Code: AB2CD'] and 'No public link yet' in L.join_lines('', 'AB2CD', '')[0]


def test_only_enter_or_console_reopens_the_console():
    assert L.key_action('') == 'open' and L.key_action('  \n') == 'open' and L.key_action('Console') == 'console'
    assert L.key_action('new') == 'new' and L.key_action(' NEW ') == 'new'
    assert L.key_action('x') is None and L.key_action('hello there') is None


def test_a_stalled_download_ends_in_a_plain_message(monkeypatch, tmp_path):
    monkeypatch.setattr(L, 'BIN', tmp_path / 'bin'); monkeypatch.setattr(L.shutil, 'which', lambda n: None)
    def stalled(*a, **k): raise TimeoutError('timed out')
    monkeypatch.setattr(L.urllib.request, 'urlretrieve', stalled)
    with pytest.raises(SystemExit) as e: L.cloudflared()
    assert 'did not finish' in str(e.value) and 'internet connection' in str(e.value)


def test_a_second_enter_within_five_seconds_is_ignored():
    assert not L.reopen_ok(100.0, 98.0) and not L.reopen_ok(100.0, 95.5)
    assert L.reopen_ok(100.0, 95.0) and L.reopen_ok(200.0, 100.0)


def test_console_prefers_chrome_and_falls_back_to_the_default_browser(monkeypatch):
    """Loop 8: Chrome when installed, the default browser otherwise."""
    started, opened = [], []
    monkeypatch.setattr(L.subprocess, 'Popen', lambda cmd, *a, **k: started.append(cmd))
    monkeypatch.setattr(L.webbrowser, 'open', lambda u: opened.append(u) or True)
    monkeypatch.setattr(L, 'find_chrome', lambda: '/x/chrome')
    L.open_console('https://x.example/classroom'); assert started == [['/x/chrome', 'https://x.example/classroom']] and not opened
    monkeypatch.setattr(L, 'find_chrome', lambda: None)
    L.open_console('https://y.example/classroom'); assert opened == ['https://y.example/classroom']


def test_ready_block_prints_the_build_so_the_copy_on_the_laptop_can_be_told_apart():
    """Loop 9: the black window names its build (the number in VERSION and the short commit hash, from git or from the BUILD file in a zip), and VERSION moves with every merge."""
    b = L.build_id(); assert re.fullmatch(r'\d+ [0-9a-f]{4,40}|\d+', b), b
    src = (ROOT / 'start_cambridge.py').read_text(); assert "ready_lines(build_id(), " in src; assert all(L.ready_lines('111 abc', s)[0].startswith('READY. Build 111 abc.') for s in (True, False))
    assert re.fullmatch(r'\d+', (ROOT / 'VERSION').read_text().strip()) and int((ROOT / 'VERSION').read_text()) >= 95


def test_build_id_falls_back_to_the_version_file_outside_a_git_checkout(monkeypatch, tmp_path):
    (tmp_path / 'VERSION').write_text('95\n'); monkeypatch.setattr(L, 'ROOT', tmp_path)
    def no_git(*a, **k): raise FileNotFoundError('git')
    monkeypatch.setattr(L.subprocess, 'run', no_git); assert L.build_id() == '95'
    class R: returncode = 128; stdout = ''
    monkeypatch.setattr(L.subprocess, 'run', lambda *a, **k: R()); assert L.build_id() == '95'
    (tmp_path / 'BUILD').write_text('$Format:%h$\n'); assert L.build_id() == '95'   # a copy that git never expanded prints the number alone


def test_a_zip_prints_the_same_hash_as_a_checkout(monkeypatch, tmp_path):
    """Loop 10: the zip has no .git, so the commit hash comes from the BUILD file that git expands when the zip is made."""
    (tmp_path / 'VERSION').write_text('96\n'); (tmp_path / 'BUILD').write_text('ac040ef\n'); monkeypatch.setattr(L, 'ROOT', tmp_path)
    def no_git(*a, **k): raise FileNotFoundError('git')
    monkeypatch.setattr(L.subprocess, 'run', no_git); assert L.build_id() == '96 ac040ef'
    class R: returncode = 0; stdout = 'ac040ef\n'
    monkeypatch.setattr(L.subprocess, 'run', lambda *a, **k: R()); assert L.build_id() == '96 ac040ef'   # git and the file agree


def test_git_archive_fills_the_build_file_with_the_commit_hash(tmp_path):
    import subprocess as sp, zipfile
    z = tmp_path / 'x.zip'; r = sp.run(['git', 'archive', '--format=zip', '-o', str(z), 'HEAD'], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0: pytest.skip('not a git checkout')
    head = sp.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    attrs = (ROOT / '.gitattributes').read_text(); assert 'BUILD export-subst' in attrs and (ROOT / 'BUILD').read_text().strip() == '$Format:%h$'
    with zipfile.ZipFile(z) as f:
        if 'BUILD' not in f.namelist(): pytest.skip('BUILD is not committed yet')
        got = f.read('BUILD').decode().strip()
    assert re.fullmatch(r'[0-9a-f]{7,40}', got) and (got.startswith(head) or head.startswith(got)), (got, head)


def test_quick_edit_is_cleared_only_on_windows_and_never_raises(monkeypatch):
    monkeypatch.setattr(L.os, 'name', 'posix'); L.disable_quick_edit()   # off Windows: nothing happens
    src = (ROOT / 'start_cambridge.py').read_text()
    assert 'GetConsoleMode' in src and 'SetConsoleMode' in src and '~0x0040' in src and 'disable_quick_edit()' in src.split('def main')[1]


def test_only_enter_or_console_reopens_the_console():
    assert L.key_action('') == 'open' and L.key_action('  \n') == 'open' and L.key_action('Console') == 'console'
    assert L.key_action('new') == 'new' and L.key_action(' NEW ') == 'new'
    assert L.key_action('x') is None and L.key_action('hello there') is None


def test_a_stalled_download_ends_in_a_plain_message(monkeypatch, tmp_path):
    monkeypatch.setattr(L, 'BIN', tmp_path / 'bin'); monkeypatch.setattr(L.shutil, 'which', lambda n: None)
    def stalled(*a, **k): raise TimeoutError('timed out')
    monkeypatch.setattr(L.urllib.request, 'urlretrieve', stalled)
    with pytest.raises(SystemExit) as e: L.cloudflared()
    assert 'did not finish' in str(e.value) and 'internet connection' in str(e.value)


def test_a_second_enter_within_five_seconds_is_ignored():
    assert not L.reopen_ok(100.0, 98.0) and not L.reopen_ok(100.0, 95.5)
    assert L.reopen_ok(100.0, 95.0) and L.reopen_ok(200.0, 100.0)


def test_console_prefers_chrome_and_falls_back_to_the_default_browser(monkeypatch):
    """Loop 8: Chrome when installed, the default browser otherwise."""
    started, opened = [], []
    monkeypatch.setattr(L.subprocess, 'Popen', lambda cmd, *a, **k: started.append(cmd))
    monkeypatch.setattr(L.webbrowser, 'open', lambda u: opened.append(u) or True)
    monkeypatch.setattr(L, 'find_chrome', lambda: '/x/chrome')
    L.open_console('https://x.example/classroom'); assert started == [['/x/chrome', 'https://x.example/classroom']] and not opened
    monkeypatch.setattr(L, 'find_chrome', lambda: None)
    L.open_console('https://y.example/classroom'); assert opened == ['https://y.example/classroom']


def test_ready_block_prints_the_build_so_the_copy_on_the_laptop_can_be_told_apart():
    """Loop 9: the black window names its build (the number in VERSION and the short commit hash, from git or from the BUILD file in a zip), and VERSION moves with every merge."""
    b = L.build_id(); assert re.fullmatch(r'\d+ [0-9a-f]{4,40}|\d+', b), b
    src = (ROOT / 'start_cambridge.py').read_text(); assert "ready_lines(build_id(), " in src; assert all(L.ready_lines('111 abc', s)[0].startswith('READY. Build 111 abc.') for s in (True, False))
    assert re.fullmatch(r'\d+', (ROOT / 'VERSION').read_text().strip()) and int((ROOT / 'VERSION').read_text()) >= 95


def test_build_id_falls_back_to_the_version_file_outside_a_git_checkout(monkeypatch, tmp_path):
    (tmp_path / 'VERSION').write_text('95\n'); monkeypatch.setattr(L, 'ROOT', tmp_path)
    def no_git(*a, **k): raise FileNotFoundError('git')
    monkeypatch.setattr(L.subprocess, 'run', no_git); assert L.build_id() == '95'
    class R: returncode = 128; stdout = ''
    monkeypatch.setattr(L.subprocess, 'run', lambda *a, **k: R()); assert L.build_id() == '95'


def test_quick_edit_is_cleared_before_anything_slow_starts():
    """Loop 9: a click in the black window during the 30 to 90 seconds before READY paused the launcher, so QuickEdit goes off first."""
    body = (ROOT / 'start_cambridge.py').read_text().split('def main')[1]
    assert body.index('disable_quick_edit()') < body.index('free_port()') < body.index('links.open(')


def test_without_chrome_the_black_window_says_what_to_do(monkeypatch, capsys):
    opened = []
    monkeypatch.setattr(L, 'find_chrome', lambda: None); monkeypatch.setattr(L.webbrowser, 'open', lambda u: opened.append(u) or True)
    L.open_console('https://x.example/classroom')
    out = capsys.readouterr().out
    assert opened == ['https://x.example/classroom']
    assert 'Chrome is not installed' in out and 'close this window, install Chrome and double-click again' in out and 'Copying the address does not work' in out


def test_the_launch_notes_do_not_offer_pasting_the_console_address_into_chrome():
    t = (ROOT / 'docs' / 'CAMBRIDGE_LAUNCH.md').read_text()
    assert 'copy its address into Chrome' not in t and 'install Chrome and double-click again' in t and 'Build' in t


# Loop 12 (D_executor M2): the answers database must not sit in a synced game folder
def test_the_data_folder_is_fresh_and_outside_the_game_folder(monkeypatch, tmp_path):
    a, b = L.fresh_data_dir(), L.fresh_data_dir()
    try:
        assert a != b and a.is_dir() and not any(a.iterdir())
        assert L.ROOT.resolve() not in a.resolve().parents and a.resolve() != L.ROOT.resolve()
        env = L.server_env('pass', 8512, a)
        assert env['THV_DATA_DIR'] == str(a) and env['HOST'] == '127.0.0.1' and env['PORT'] == '8512' and env['THV_INSTRUCTOR_PASSCODE'] == 'pass'
    finally:
        import shutil; shutil.rmtree(a, ignore_errors=True); shutil.rmtree(b, ignore_errors=True)
    # a temporary location inside the game folder is refused with a plain message
    inside = L.ROOT / 'server' / 'data' / 'thv_probe'
    monkeypatch.setattr(L.tempfile, 'mkdtemp', lambda prefix='': (inside.mkdir(parents=True, exist_ok=True), str(inside))[1])
    try:
        with pytest.raises(SystemExit) as e: L.fresh_data_dir()
        assert 'inside the game folder' in str(e.value) and not inside.exists()
    finally:
        import shutil; shutil.rmtree(inside, ignore_errors=True)


def test_main_starts_the_server_with_that_folder_and_removes_it_at_the_end():
    body = (ROOT / 'start_cambridge.py').read_text().split('def main')[1]
    assert 'else fresh_data_dir()' in body and 'env = server_env(passcode, port, data_dir)' in body and 'shutil.rmtree(data_dir' in body
    assert body.index('fresh_data_dir()') < body.index("'server.app'")


def test_the_launch_notes_match_the_launcher_loop_12():
    t = (ROOT / 'docs' / 'CAMBRIDGE_LAUNCH.md').read_text()
    assert f"Build {(ROOT / 'VERSION').read_text().strip()} " in t and 'Build 96' not in t and 'eugendimant.github.io/go' in t and 'Join the live class' not in t
    assert 'C:\\thv_tmp' in t and 'temporary folder' in t


# Loop 13 (D_executor F2, F4, C5)
def test_stale_data_folders_from_earlier_launches_are_removed_and_a_running_one_is_not(tmp_path):
    import os
    old, fresh, other = tmp_path / 'thv_data_old', tmp_path / 'thv_data_fresh', tmp_path / 'keep_me'
    for d in (old, fresh, other): d.mkdir(); (d / 'thv.sqlite3').write_text('x')
    long_ago = time.time() - 5 * 3600
    for f in (old / 'thv.sqlite3', old, other / 'thv.sqlite3', other): os.utime(f, (long_ago, long_ago))
    assert L.clean_stale_data_dirs(base=tmp_path) == 1
    assert not old.exists() and fresh.exists() and other.exists()   # only thv_data_ folders, only the stale ones
    assert L.clean_stale_data_dirs(base=tmp_path / 'missing') == 0   # never raises
    body = (ROOT / 'start_cambridge.py').read_text().split('def main')[1]
    assert body.index('clean_stale_data_dirs()') < body.index('fresh_data_dir()')


def test_the_notes_no_longer_say_closing_the_window_deletes_the_answers_folder():
    t, src = (ROOT / 'docs' / 'CAMBRIDGE_LAUNCH.md').read_text(), (ROOT / 'start_cambridge.py').read_text()
    assert 'deletes that folder when the black window closes' not in t and 'with its X' in t
    assert 'Close this window to stop everything.' not in src.split('"""')[1] and 'Ctrl+C' in src.split('"""')[1]


def test_build_id_reads_git_head_directly_when_git_and_the_build_file_give_nothing(monkeypatch, tmp_path):
    h40 = 'ab12cd3' + 'e' * 33
    (tmp_path / 'VERSION').write_text('99\n'); (tmp_path / 'BUILD').write_text('$Format:%h$\n'); monkeypatch.setattr(L, 'ROOT', tmp_path)
    def no_git(*a, **k): raise FileNotFoundError('git')
    monkeypatch.setattr(L.subprocess, 'run', no_git)
    assert L.build_id() == '99'   # no .git at all: the number alone
    g = tmp_path / '.git'; (g / 'refs' / 'heads').mkdir(parents=True)
    (g / 'HEAD').write_text('ref: refs/heads/main\n'); (g / 'refs' / 'heads' / 'main').write_text(h40 + '\n')
    assert L.build_id() == '99 ab12cd3'   # a branch whose ref file holds the hash
    (g / 'refs' / 'heads' / 'main').unlink(); (g / 'packed-refs').write_text(f'# pack-refs with: peeled fully-peeled sorted\n{h40} refs/heads/main\n')
    assert L.build_id() == '99 ab12cd3'   # a branch that lives only in packed-refs
    (g / 'HEAD').write_text(h40 + '\n'); assert L.build_id() == '99 ab12cd3'   # a detached HEAD
    (g / 'HEAD').write_text('ref: refs/heads/gone\n'); assert L.build_id() == '99'
    (tmp_path / 'BUILD').write_text('ac040ef\n'); assert L.build_id() == '99 ac040ef'   # an expanded BUILD file still comes first


def test_build_id_of_this_checkout_has_a_hash_even_with_git_off_the_path(monkeypatch):
    if not (ROOT / '.git').exists(): pytest.skip('not a git checkout')
    def no_git(*a, **k): raise FileNotFoundError('git')
    monkeypatch.setattr(L.subprocess, 'run', no_git)
    if (ROOT / 'BUILD').read_text().strip() != '$Format:%h$': pytest.skip('BUILD already expanded')
    assert re.fullmatch(r'\d+ [0-9a-f]{7}', L.build_id()), L.build_id()


def test_quit_and_rehearse_are_keys():
    assert L.key_action('quit\n') == 'quit' and L.key_action(' QUIT ') == 'quit' and L.key_action('q') is None and L.key_action('Rehearse\n') == 'rehearse'
    assert 'No answer has been lost' in '\n'.join(L.tunnel_down_lines())


def test_a_dead_tunnel_and_a_dead_server_are_replaced_and_the_answers_stay(tmp_path, monkeypatch, capsys):
    """The class repairs itself: a second tunnel stands by, a stopped one is replaced, a stopped server starts again with the same answers, and only `quit` ends the class and removes the folder."""
    stub = tmp_path / 'cloudflared_stub.py'
    stub.write_text("import sys, time, pathlib\nf = pathlib.Path(__file__).with_name('n'); n = int(f.read_text()) + 1 if f.exists() else 1; f.write_text(str(n))\nprint(f'INF |  https://tunnel-number-{n}.trycloudflare.com  |', flush=True)\nprint('INF Registered tunnel connection', flush=True)\ntime.sleep(600)\n")
    monkeypatch.setattr(L.tempfile, 'gettempdir', lambda: str(tmp_path))
    port, servers, tunnels, opened = {}, [], [], []
    real_free, real_ok, real_popen = L.free_port, L.get_ok, subprocess.Popen
    def popen(cmd, *a, **k):
        t = cmd[0] == 'STUB'; p = real_popen([sys.executable, str(stub)] + cmd[1:] if t else cmd, *a, **k)
        if t: tunnels.append(p)
        elif 'server.app' in cmd: servers.append(p)
        return p
    monkeypatch.setattr(L, 'free_port', lambda: port.setdefault('p', real_free(8650)))
    monkeypatch.setattr(L, 'cloudflared', lambda: 'STUB'); posted = []; monkeypatch.setattr(L, 'publish', lambda code, links: posted.append((code, links)) or L_SHORT)
    monkeypatch.setattr(L.subprocess, 'Popen', popen); monkeypatch.setattr(L, 'find_chrome', lambda: None)
    monkeypatch.setattr(L, 'findable', lambda url: True); monkeypatch.setattr(L, 'get_ok', lambda url, t: real_ok(L.URL_RE.sub(f'http://127.0.0.1:{port["p"]}', url), t))
    monkeypatch.setattr(L.webbrowser, 'open', lambda u: opened.append(u) or True)
    threading.Thread(target=L.main, daemon=True).start()
    def until(f, what):
        for _ in range(120):
            if f(): return
            time.sleep(.25)
        pytest.fail(what)
    def state():
        import base64
        d = json.loads(base64.urlsafe_b64decode(opened[0].split('#launch=')[1] + '==')); q = urllib.request.Request(f'http://127.0.0.1:{port["p"]}/api/rooms/{d["code"]}', headers={'X-Instructor-Key': d['secret']})
        try:
            with urllib.request.urlopen(q, timeout=5) as r: return json.load(r)
        except OSError: return {}
    try:
        until(lambda: opened and len(state().get('links', [])) == 2, 'no second link')
        assert state()['short'] == L_SHORT and state()['public'].startswith('https://tunnel-number-1.')
        tunnels[0].terminate()
        until(lambda: any('number-2.' in u for u in posted[-1][1]) and not any('number-1.' in u for u in posted[-1][1]) and len(state().get('links', [])) == 2, 'the dead tunnel was not replaced')
        assert state()['public'].startswith('https://tunnel-number-2.') and not any('number-1.' in u for u in state()['links'])
        servers[0].terminate()
        until(lambda: len(servers) == 2 and len(state().get('links', [])) == 2, 'the server was not started again')
        out = capsys.readouterr().out; assert 'second link' in out and 'restarted by itself' in out
        assert len(list(tmp_path.glob('thv_data_*'))) == 1
    finally:
        L.STOP.set()
    until(lambda: not list(tmp_path.glob('thv_data_*')) and all(p.poll() is not None for p in servers + tunnels), 'something was left running')


@pytest.mark.parametrize('dead', [1, 2])
def test_a_silent_try_for_the_link_gets_another_beside_it(tmp_path, monkeypatch, dead):
    """26 Dec 2026: on one of three Windows runs the first tunnel never answered, and the slides waited ninety seconds for it. Now a second try starts beside a silent one, over TCP, and the first that answers wins."""
    stub = tmp_path / 'stub.py'; stub.write_text("import sys, time\nprint(f'https://try-number-{sys.argv[1]}.trycloudflare.com', flush=True)\nprint('INF Registered tunnel connection', flush=True)\ntime.sleep(600)\n"); real_popen, tries = subprocess.Popen, []
    def popen(cmd, *a, **k): p = real_popen([sys.executable, str(stub), str(len(tries) + 1)], *a, **k); tries.append((cmd, p)); return p
    def get_ok(url, t):
        if int(url.split('number-')[1].split('.')[0]) > dead: return True
        time.sleep(t); return False
    monkeypatch.setattr(L.subprocess, 'Popen', popen); monkeypatch.setattr(L, 'findable', lambda url: True); monkeypatch.setattr(L, 'get_ok', get_ok); monkeypatch.setattr(L, 'DIAL_GAP', .6); monkeypatch.setattr(L, 'DIAL_LIFE', 6)
    links = L.Links('STUB', 1, 'x'); t = time.time()
    assert links.open(.2) == '' and len(tries) == 1 and time.time() - t < 1   # it never holds the slides back longer than it was told to
    assert links.open(5) == f'https://try-number-{dead + 1}.trycloudflare.com' == links.public and links.up() == [links.public] and time.time() - t < 5
    assert '--protocol' not in tries[0][0] and tries[1][0][2:4] == ['--protocol', 'http2'] and not links.dials
    for _, p in tries[:-1]: p.wait(5)   # the tries that lost are gone
    links.close(links.tunnels[0]); tries[-1][1].wait(5)


def test_every_try_for_the_link_failing_says_why(monkeypatch):
    real_popen = subprocess.Popen; monkeypatch.setattr(L.subprocess, 'Popen', lambda cmd, *a, **k: real_popen([sys.executable, '-c', "print('failed to request quick Tunnel: no such host')"], *a, **k))
    links = L.Links('STUB', 1, 'x')
    with pytest.raises(SystemExit) as e: links.open(20)
    assert 'Check the internet connection' in str(e.value) and not links.dials and not links.tunnels


def test_a_network_that_lets_no_link_out_tells_the_presenter_what_to_do_once(monkeypatch):
    """After a minute and a half without any way in, the black window and the private screen name the way round it. Both stop saying so once a link is there."""
    links, told = L.Links('STUB', 1, 'x'), []; monkeypatch.setattr(links, 'tell', lambda: told.append(links.stuck)); monkeypatch.setattr(links, 'shorten', lambda now: None)
    def silent(wait=0): raise SystemExit('none')
    monkeypatch.setattr(links, 'open', silent); t = links.lit
    assert not any('NO WAY IN' in x for x in links.tend(t + 80)) and not links.stuck
    assert any('hotspot' in x for x in links.tend(t + 95)) and told == [True] and not any('NO WAY IN' in x for x in links.tend(t + 100)) and told == [True]
    p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); there = {'p': p, 'url': PUBLIC, 'bad': 0, 'tcp': False}; links.tunnels, links.checked = [there], t + 110
    try: links.tend(t + 110); assert told[-1] is False and not links.stuck and not any('NO WAY IN' in x for x in links.tend(t + 112))
    finally: p.terminate(); p.wait(5)


def test_the_class_opens_without_a_public_link_and_gets_one_later(tmp_path, monkeypatch, capsys):
    """No internet at 14:40: the slides open all the same, the projector says that the way in opens shortly, and the link appears once Cloudflare answers."""
    pw = pytest.importorskip('playwright.sync_api')
    monkeypatch.setattr(L.tempfile, 'gettempdir', lambda: str(tmp_path)); port, opened, net = L.free_port(8700), [], []
    def cloudflared():
        if not net: raise SystemExit('The download did not finish (no internet).')
        return 'STUB'
    stub = tmp_path / 'stub.py'; stub.write_text("import time\nprint('https://late-but-there-now.trycloudflare.com', flush=True)\nprint('INF Registered tunnel connection', flush=True)\ntime.sleep(600)\n"); real_ok, real_popen = L.get_ok, subprocess.Popen
    monkeypatch.setattr(L, 'cloudflared', cloudflared); monkeypatch.setattr(L, 'free_port', lambda: port); monkeypatch.setattr(L, 'publish', lambda code, links: K.SHORT)
    monkeypatch.setattr(L.subprocess, 'Popen', lambda cmd, *a, **k: real_popen([sys.executable, str(stub)] if cmd[0] == 'STUB' else cmd, *a, **k)); monkeypatch.setattr(L, 'find_chrome', lambda: None)
    monkeypatch.setattr(L, 'findable', lambda url: True); monkeypatch.setattr(L, 'get_ok', lambda url, t: real_ok(L.URL_RE.sub(f'http://127.0.0.1:{port}', url), t)); monkeypatch.setattr(L.webbrowser, 'open', lambda u: opened.append(u) or True)
    run = threading.Thread(target=L.main, daemon=True); run.start()
    try:
        for _ in range(80):
            if opened: break
            time.sleep(.25)
        assert opened and opened[0].startswith(f'http://127.0.0.1:{port}/'), 'the class did not open'
        with pw.sync_playwright() as p:
            b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1280, 'height': 720}); pg.goto(opened[0]); pg.wait_for_selector('.join-url')
            assert 'opens shortly' in pg.inner_text('.join-url') and '127.0.0.1' not in pg.inner_text('.join-banner')
            net.append(1); pg.wait_for_selector('.join-url:has-text("eugendimant.github.io/go")', timeout=30000); assert pg.locator('.join-banner svg.qr').count(); b.close()
        out = capsys.readouterr().out; assert 'slides open all the same' in out and 'Join at:     eugendimant.github.io/go' in out
    finally: L.STOP.set(); run.join(20)


def test_a_laptop_that_leaves_in_the_middle_writes_nothing_into_the_black_window(capfd):
    """26 Dec 2026: one closed tab filled the presenter's window with fifty lines of error text and pushed the join address out of sight. A real fault still shows."""
    from server import app
    srv = app.Server(('127.0.0.1', 0), app.Handler)
    for fault, shown in ((ConnectionAbortedError(10053, 'aborted'), False), (BrokenPipeError(), False), (KeyError('real'), True)):
        try: raise fault
        except Exception: srv.handle_error(None, ('127.0.0.1', 1))
        assert ('Traceback' in capfd.readouterr().err) == shown
    srv.server_close(); assert L.server_env('p', 1, ROOT)['THV_QUIET'] == '1'


def test_thirty_simulated_students_fill_a_rehearsal(tmp_path):
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'p.sqlite3'); app.LIMIT = app.Limiter(); srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    s = app.STORE.create('x', 'cambridge-emba-2027'); stop = threading.Event(); t = threading.Thread(target=L.rehearse, args=(srv.server_address[1], s['code'], stop, .03), daemon=True); t.start()
    try:
        for cid in ['pause'] + cl.PRESETS['cambridge-emba-2027']['ids']:
            if cid != 'pause': app.STORE.control(s['code'], s['secret'], 'open', cid)
            for _ in range(100):
                d = app.STORE.state(s['code'], True)
                if (d['participants'] if cid == 'pause' else d['responses']) == 30: break
                time.sleep(.1)
            else: pytest.fail(cid)
            if cid != 'pause': app.STORE.control(s['code'], s['secret'], 'close' if cid == 'mm-class-dilemma-poll' else 'reveal')
        assert sum(bool(v['note']) for v in app.STORE.state(s['code'], True)['voices']) > 10 and 'voices' not in app.STORE.state(s['code'])
        rec = L.Record(srv.server_address[1], s, 'Rehearsal', tmp_path / 'class records'); assert rec.write(time.time()) and rec.path.name.startswith('Rehearsal 20')   # the presenter's own page about the class: what the room said, never who said it
        h = rec.path.read_text(encoding='utf-8'); assert 'The fixes they named' in h and 'The middle guess was' in h and not [v['name'] for v in app.STORE.state(s['code'], True)['voices'] if v['name'] and v['name'] in h]
    finally: stop.set(); t.join(5); srv.shutdown()
    assert not t.is_alive()


def test_the_load_check_fills_a_room_of_its_own_and_says_what_happened(tmp_path):
    import threading
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'l.sqlite3'); app.LIMIT = app.Limiter(); srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start(); port = srv.server_address[1]
    try:
        out = L.load_check(f'http://127.0.0.1:{port}', port, '', 40, 8)
        assert out[0].startswith('40 of 40 laptops joined and answered.') and out[0].endswith(' 0 failed.') and out[1] == 'The link is ready for the room.', out
        gone = L.load_check('http://127.0.0.1:9', port, '', 4, 2); assert gone[0].startswith('0 of 4') and 'struggled' in gone[1]
    finally: srv.shutdown()
    assert L.key_action(' Test ') == 'test'


def test_a_server_that_runs_without_answering_is_found_after_three_looks():
    import http.server, threading
    hang = threading.Event()
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self): self.send_response(500 if hang.is_set() else 200); self.end_headers()
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    p = L.Pulse(f'http://127.0.0.1:{srv.server_address[1]}/', gap=0)
    assert not any(p.lost(time.time()) for _ in range(4)); hang.set(); assert [p.lost(time.time()) for _ in range(3)] == [False, False, True]
    hang.clear(); assert not p.lost(time.time()) and p.missed == 0; srv.shutdown()


def test_only_quit_ends_the_class():
    src = Path(L.__file__).read_text(encoding='utf-8'); loop = src[src.index('while not STOP.is_set():   # whatever goes wrong'):src.index("ended = True; say('Stopping the class")]
    assert 'break' not in loop and 'except Exception' in loop and 'ignore_ctrl_c(); disable_quick_edit()' in src
