"""start_cambridge.py: the one-click launcher for the Cambridge class (server + free Cloudflare quick tunnel).
The real tunnel needs Cloudflare's network; here a stub cloudflared prints the same lines and the browser
routes the public https address to the local server, so the hand-off and the join banner are tested end to end."""
import base64, json, re, subprocess, sys, threading, time, urllib.error, urllib.request
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import start_cambridge as L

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
    monkeypatch.setattr(L, 'shorten', lambda *a, **k: '')   # no real shortener in the test run
    monkeypatch.setattr(L.subprocess, 'Popen', popen)
    monkeypatch.setattr(L, 'get_ok', lambda url, t: real_ok(url.replace(PUBLIC, f'http://127.0.0.1:{port["p"]}'), t))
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
            assert pg.inner_text('.join-url').replace('\n', '') == f'{PUBLIC[8:]}/?room={code}'   # no '&edition=...' on the projected screen
            pg.click('[data-act=projector]:not(.proj-exit)')
            h, q = pg.eval_on_selector('.join-url', 'e => [...e.querySelectorAll(":scope > span")].map(s => [...s.getClientRects()].map(r => Math.round(r.top)))')
            assert len(h) == 1 and len(q) == 1, (h, q)   # neither the host nor /?room=... is broken inside (at most one break, before /?room)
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


def test_shorten_gives_a_short_address_that_redirects_to_the_room():
    seen = []
    def opener(u, timeout=0):
        seen.append(u)
        if u.startswith('https://is.gd/create.php'): return _Resp('https://is.gd/thvabc12')
        return _Resp('', 200, 'https://x.trycloudflare.com/?room=ABC12&edition=cambridge')
    assert L.shorten('https://x.trycloudflare.com/?room=ABC12&edition=cambridge', 'ABC12', opener) == 'is.gd/thvabc12'
    assert 'shorturl=thvabc12' in seen[0]


def test_shorten_falls_back_and_never_returns_a_broken_link():
    def refuses(u, timeout=0): raise OSError('refused')
    assert L.shorten('https://x.trycloudflare.com/?room=ABC12', 'ABC12', refuses) == ''
    def wrong_target(u, timeout=0):
        if 'create' in u or 'api-create' in u: return _Resp('https://is.gd/abcdef')
        return _Resp('', 200, 'https://example.com/')   # does not lead to the room
    assert L.shorten('https://x.trycloudflare.com/?room=ABC12', 'ABC12', wrong_target) == ''
    def tiny_only(u, timeout=0):
        if u.startswith('https://is.gd/create'): raise OSError('blocked')
        if 'tinyurl.com/api-create' in u: return _Resp('https://tinyurl.com/y3abcd')
        return _Resp('', 200, 'https://x.trycloudflare.com/?room=ABC12')
    assert L.shorten('https://x.trycloudflare.com/?room=ABC12', 'ABC12', tiny_only) == 'tinyurl.com/y3abcd'
    def junk(u, timeout=0): return _Resp('Error: please enter a valid URL')
    assert L.shorten('https://x.trycloudflare.com/?room=ABC12', 'ABC12', junk) == ''


def test_a_shortener_preview_page_is_never_used():
    """Loop 2: TinyURL (or is.gd) may show a human a preview or warning page that a redirect check does not see."""
    long_url = 'https://x.trycloudflare.com/?room=ABC12&edition=cambridge'
    assert not L.interstitial(long_url, '<html><title>The Human Variable</title>', long_url)
    assert L.interstitial('https://tinyurl.com/preview?x', '<html>', long_url)   # still on the shortener
    assert L.interstitial(long_url, '<html><h1>TinyURL preview: this link goes to</h1>', long_url)
    assert L.interstitial('https://is.gd/stats.php?url=abc', '', long_url)
    def preview_only(u, timeout=0):
        if 'create' in u: return _Resp('https://tinyurl.com/y3abcd')
        return _Resp('<h1>Preview of tinyurl.com/y3abcd</h1>', 200, long_url)   # the address looks right, the page is a warning
    assert L.shorten(long_url, 'ABC12', preview_only) == ''
    def is_gd_preview_then_tiny(u, timeout=0):
        if u.startswith('https://is.gd/create'): return _Resp('https://is.gd/abcdef')
        if 'is.gd/abcdef' in u: return _Resp('Preview: is.gd link check', 200, long_url)
        if 'tinyurl.com/api-create' in u: return _Resp('https://tinyurl.com/y3abcd')
        return _Resp('<html>game</html>', 200, long_url)
    assert L.shorten(long_url, 'ABC12', is_gd_preview_then_tiny) == 'tinyurl.com/y3abcd'


def test_quick_edit_is_cleared_only_on_windows_and_never_raises(monkeypatch):
    monkeypatch.setattr(L.os, 'name', 'posix'); L.disable_quick_edit()   # off Windows: nothing happens
    src = (ROOT / 'start_cambridge.py').read_text()
    assert 'GetConsoleMode' in src and 'SetConsoleMode' in src and '~0x0040' in src and 'disable_quick_edit()' in src.split('def main')[1]


def test_console_shows_the_short_address_when_the_launcher_supplies_one():
    src = (ROOT / 'src' / 'classroom.js').read_text()
    assert 'S.short ?' in src and 'S.short' in src


def test_no_short_link_says_so_plainly_and_names_where_the_long_link_is():
    """Round 1 council: when both shorteners fail the room must type the long address, so the black window says that in one clear line."""
    session = {'code': 'AB2CD'}
    lines = L.join_lines(PUBLIC, session)
    text = '\n'.join(lines)
    assert lines[0].lstrip().startswith('NO SHORT LINK') and 'type the long address' in lines[0]
    assert f'{PUBLIC}/?room=AB2CD' in text and 'instructor console' in text
    ok = L.join_lines(PUBLIC, session | {'short': 'is.gd/thvab2cd'})
    assert ok[0] == '  Join link:   is.gd/thvab2cd' and ok[1].lstrip().startswith('Long join link: ') and '?room=' in ok[1] and len(ok) == 2 and 'NO SHORT LINK' not in '\n'.join(ok)


def test_only_enter_or_console_reopens_the_console():
    assert L.key_action('') == 'open' and L.key_action('  \n') == 'open' and L.key_action('Console') == 'console'
    assert L.key_action('new') == 'new' and L.key_action(' NEW ') == 'new'
    assert L.key_action('x') is None and L.key_action('hello there') is None


def test_a_stalled_download_ends_in_a_plain_message(monkeypatch, tmp_path):
    monkeypatch.setattr(L, 'BIN', tmp_path / 'bin'); monkeypatch.setattr(L.shutil, 'which', lambda n: None)
    def stalled(*a, **k): raise TimeoutError('timed out')
    monkeypatch.setattr(L.urllib.request, 'urlretrieve', stalled)
    with pytest.raises(SystemExit) as e: L.cloudflared()
    assert 'did not finish' in str(e.value) and 'double-click again' in str(e.value)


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


def test_console_shows_the_short_address_when_the_launcher_supplies_one():
    src = (ROOT / 'src' / 'classroom.js').read_text()
    assert 'S.short ?' in src and 'S.short' in src


def test_no_short_link_says_so_plainly_and_names_where_the_long_link_is():
    """Round 1 council: when both shorteners fail the room must type the long address, so the black window says that in one clear line."""
    session = {'code': 'AB2CD'}
    lines = L.join_lines(PUBLIC, session)
    text = '\n'.join(lines)
    assert lines[0].lstrip().startswith('NO SHORT LINK') and 'type the long address' in lines[0]
    assert f'{PUBLIC}/?room=AB2CD' in text and 'instructor console' in text
    ok = L.join_lines(PUBLIC, session | {'short': 'is.gd/thvab2cd'})
    assert ok[0] == '  Join link:   is.gd/thvab2cd' and ok[1].lstrip().startswith('Long join link: ') and '?room=' in ok[1] and len(ok) == 2 and 'NO SHORT LINK' not in '\n'.join(ok)


def test_only_enter_or_console_reopens_the_console():
    assert L.key_action('') == 'open' and L.key_action('  \n') == 'open' and L.key_action('Console') == 'console'
    assert L.key_action('new') == 'new' and L.key_action(' NEW ') == 'new'
    assert L.key_action('x') is None and L.key_action('hello there') is None


def test_a_stalled_download_ends_in_a_plain_message(monkeypatch, tmp_path):
    monkeypatch.setattr(L, 'BIN', tmp_path / 'bin'); monkeypatch.setattr(L.shutil, 'which', lambda n: None)
    def stalled(*a, **k): raise TimeoutError('timed out')
    monkeypatch.setattr(L.urllib.request, 'urlretrieve', stalled)
    with pytest.raises(SystemExit) as e: L.cloudflared()
    assert 'did not finish' in str(e.value) and 'double-click again' in str(e.value)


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
    assert body.index('disable_quick_edit()') < body.index('free_port()') < body.index('cloudflared()')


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
    assert 'data_dir = fresh_data_dir()' in body and 'env = server_env(passcode, port, data_dir)' in body and 'shutil.rmtree(data_dir' in body
    assert body.index('fresh_data_dir()') < body.index("'server.app'")


def test_the_launch_notes_match_the_launcher_loop_12():
    t = (ROOT / 'docs' / 'CAMBRIDGE_LAUNCH.md').read_text()
    assert 'Build 112 ' in t and 'Build 96' not in t and 'Join a class' in t and 'Join the live class' not in t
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
    stub.write_text("import sys, time, pathlib\nf = pathlib.Path(__file__).with_name('n'); n = int(f.read_text()) + 1 if f.exists() else 1; f.write_text(str(n))\nprint(f'INF |  https://tunnel-number-{n}.trycloudflare.com  |', flush=True)\ntime.sleep(600)\n")
    monkeypatch.setattr(L.tempfile, 'gettempdir', lambda: str(tmp_path))
    port, servers, tunnels, opened = {}, [], [], []
    real_free, real_ok, real_popen = L.free_port, L.get_ok, subprocess.Popen
    def popen(cmd, *a, **k):
        t = cmd[0] == 'STUB'; p = real_popen([sys.executable, str(stub)] + cmd[1:] if t else cmd, *a, **k)
        if t: tunnels.append(p)
        elif 'server.app' in cmd: servers.append(p)
        return p
    monkeypatch.setattr(L, 'free_port', lambda: port.setdefault('p', real_free(8650)))
    monkeypatch.setattr(L, 'cloudflared', lambda: 'STUB'); monkeypatch.setattr(L, 'shorten', lambda url, code, again=False: 'is.gd/second' if again else 'is.gd/first')
    monkeypatch.setattr(L.subprocess, 'Popen', popen); monkeypatch.setattr(L, 'find_chrome', lambda: None)
    monkeypatch.setattr(L, 'get_ok', lambda url, t: real_ok(L.URL_RE.sub(f'http://127.0.0.1:{port["p"]}', url), t))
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
        assert state()['short'] == 'is.gd/first' and state()['public'].startswith('https://tunnel-number-1.')
        tunnels[0].terminate()
        until(lambda: state().get('short') == 'is.gd/second' and len(state().get('links', [])) == 2, 'the dead tunnel was not replaced')
        assert state()['public'].startswith('https://tunnel-number-2.') and not any('number-1.' in u for u in state()['links'])
        servers[0].terminate()
        until(lambda: len(servers) == 2 and len(state().get('links', [])) == 2, 'the server was not started again')
        out = capsys.readouterr().out; assert 'second link' in out and 'restarted by itself' in out
        assert len(list(tmp_path.glob('thv_data_*'))) == 1
    finally:
        L.STOP.set()
    until(lambda: not list(tmp_path.glob('thv_data_*')) and all(p.poll() is not None for p in servers + tunnels), 'something was left running')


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
