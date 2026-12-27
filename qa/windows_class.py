"""The class on a real Windows computer, the way the presenter starts it: double-click, black window, public link, Chrome. Four students join over that link in Edge, Firefox, WebKit (Safari's engine) and on an iPhone-sized WebKit
and answer every decision by hand while the clicker key alone moves the show. Run by .github/workflows/windows.yml. A small stand-in deck takes the place of the slides, which are not in this repository."""
import base64, json, os, pathlib, re, socket, subprocess, sys, threading, time, urllib.request
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from server import classroom as cl
OUT = pathlib.Path(os.environ.get('SHOTS', 'shots')); OUT.mkdir(exist_ok=True)
FOLDER = pathlib.Path('C:/Cowork test/Universität/2 The Human Variable'); GAME = pathlib.Path('C:/thv/game')
DECK = """<!doctype html><meta charset=utf-8><title>deck</title><body style="background:#000;color:#fff;font:60px Arial"><h1 id=t></h1><script>
const P = Array.from({ length: 22 }, (_, i) => i), starts = [1,2,4,5,7,8,9,10,11,12,13,15,16,17,18,19,20,21,22]; let i = 0;
const go = n => { i = n; t.textContent = 'slide ' + (n + 1) }; go(0);
window.live = { go, P, starts, play() { }, rest() { }, busy: () => false, get i() { return i } };</script>"""
CHROME = '--headless=new --remote-debugging-port=9333 "--screen-info={0,0 1440x900 label=laptop isInternal=1}{1440,0 1280x720 label=projector}"'   # two simulated screens, a laptop with a projector
T0 = time.time(); fails = []
def say(*a): print(f'[{time.time() - T0:6.1f}]', *a, flush=True)
def check(ok, what): say('ok  ' if ok else 'FAIL', what); ok or fails.append(what)
def ps(cmd): return subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
def chrome_link():
    for line in ps("Get-CimInstance Win32_Process -Filter \"name='chrome.exe'\" | ForEach-Object { $_.CommandLine }").splitlines():
        m = re.search(r'http://127\.0\.0\.1:\d+/show#launch=[\w-]+', line)
        if m: return m.group(0)
def names(when):
    """What Windows remembers about the names of the public links, and what it answers when asked again."""
    say(when, 'cache:', ' ; '.join(ps("Get-DnsClientCache | Where-Object { $_.Entry -like '*trycloudflare*' } | ForEach-Object { \"$($_.Entry) type $($_.Type) status $($_.Status) ttl $($_.TimeToLive) $($_.Data)\" }").split('\n')))
    for h in [re.sub('^https://', '', u) for u in LINKS]:
        for fam in (socket.AF_UNSPEC, socket.AF_INET, socket.AF_INET6):
            try: got = sorted({a[4][0] for a in socket.getaddrinfo(h, 443, fam, socket.SOCK_STREAM)})
            except OSError as e: got = e
            say(when, h[:24], fam.name, got)
def close_all():
    ps("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'start_cambridge|server.app|cloudflared|update_and_start' -or $_.Name -eq 'chrome.exe' } | Where-Object { $_.ProcessId -ne " + str(os.getpid()) + " } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")


def block(on):
    """The Windows firewall holds cloudflared back, which is what a network without a way out looks like to the class."""
    ps("Remove-NetFirewallRule -DisplayName 'thv test' -ErrorAction SilentlyContinue" if not on else f"Set-NetFirewallProfile -All -Enabled True; New-NetFirewallRule -DisplayName 'thv test' -Direction Outbound -Action Block -Program '{GAME / '.cloudflared' / 'cloudflared.exe'}'")
def freeze():
    """The game server stands still without stopping."""
    import ctypes; pids = [int(x) for x in ps("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'server.app' -and $_.Name -like 'py*' } | ForEach-Object { $_.ProcessId }").split()]
    for i in pids: h = ctypes.windll.kernel32.OpenProcess(0x0800, False, i); ctypes.windll.ntdll.NtSuspendProcess(ctypes.c_void_p(h))
    return pids
def ctrl_c(pid):
    """Ctrl+C in the window of another program."""
    return subprocess.run([sys.executable, '-c', f"import ctypes, time; k = ctypes.windll.kernel32; k.FreeConsole(); a = k.AttachConsole({pid}); k.SetConsoleCtrlHandler(None, True); b = k.GenerateConsoleCtrlEvent(0, 0); time.sleep(1); raise SystemExit(0 if a and b else 1)"]).returncode == 0
def hiccups():
    """Before the class: Ctrl+C ends an ordinary program, so the check in play() means something. The slides cannot be read, and the game starts all the same."""
    q = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], creationflags=subprocess.CREATE_NEW_CONSOLE); time.sleep(2); sent = ctrl_c(q.pid); time.sleep(2); check(sent and q.poll() is not None, 'control: Ctrl+C ends an ordinary program'); q.poll() is None and q.kill()
    deck = FOLDER / 'Session4_Test_live.html'; run = lambda: subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(FOLDER / 'update_and_start.ps1'), '-NoStart'], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
    deck.rename(deck.with_suffix('.away')); r = run(); check(r.returncode == 0 and 'from the last start' in r.stdout, 'no slides in the folder: those of the last start ' + r.stdout.strip()[-200:]); deck.with_suffix('.away').rename(deck)
    import msvcrt
    with open(deck, 'r+b') as f: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 100); r = run(); f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 100)
    check(r.returncode == 0 and 'from the last start' in r.stdout and DECK == (GAME / 'slides' / deck.name).read_text(encoding='utf-8'), 'slides that cannot be read: those of the last start ' + r.stdout.strip()[-200:])


LINKS = []
JOIN_ONLY = bool(os.environ.get('JOIN_ONLY'))   # the joining alone, on many computers at once


def pages(p, since, sec=40):
    """The show and the private screen in the Chrome that the launcher opened after `since`, once each has found its screen. The windows of before still stand for some seconds."""
    t = time.time(); got = []
    while time.time() - t < sec:
        try:
            c = p.chromium.connect_over_cdp('http://127.0.0.1:9333', timeout=5000).contexts[0]; got = [q.evaluate('[location.pathname, screenX, screenY, outerWidth, !!document.fullscreenElement, !!window.show, performance.timeOrigin / 1000]') for q in c.pages]
            if sorted(x[0] for x in got) == ['/show', '/show/desk'] and all(x[6] > since for x in got) and all(x[4] and x[5] and x[1] >= 1440 if x[0] == '/show' else x[1] < 1440 for x in got): break
        except Exception as e: got = str(e)[:200]
        time.sleep(1)
    else: check(False, f'the show fills the projector and the private screen stands on the laptop: {got}'); return None, None
    say(got); return next(q for q in c.pages if q.url.endswith('/show')), next(q for q in c.pages if q.url.endswith('/show/desk'))
def pull_the_plug():
    ps("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'start_cambridge|server.app' -or $_.Name -eq 'cloudflared.exe' } | Where-Object { $_.ProcessId -ne " + str(os.getpid()) + " } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")


def double_click():
    FOLDER.mkdir(parents=True, exist_ok=True); (FOLDER / 'Session4_Test_live.html').write_text(DECK, encoding='utf-8')
    for f in ('update_and_start.bat', 'update_and_start.ps1'): (FOLDER / f).write_bytes((ROOT / 'launcher' / f).read_bytes().replace(b'{HASH}', os.environ['GITHUB_SHA'].encode()))
    for n in (1,) if JOIN_ONLY else (1, 2):
        t = time.time(); r = subprocess.run(['cmd', '/c', str(FOLDER / 'update_and_start.bat')], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300); say(r.stdout.strip(), r.stderr.strip()[-500:])
        check(r.returncode == 0 and (GAME / 'start_cambridge.py').exists() and (GAME / 'slides' / 'Session4_Test_live.html').exists(), f'double-click {n}: update')
        if r.returncode: say('ALL FAILED: the update did not work'); sys.exit(1)
        link = None
        while not link and time.time() - t < 180: time.sleep(3); link = chrome_link()
        check(bool(link), f'double-click {n}: Chrome shows the slides after {time.time() - t:.0f} seconds'); close_all(); time.sleep(4)


class Window:
    """The black window, with its keyboard."""
    def __init__(self):
        self.lines = []; self.p = subprocess.Popen(['cmd', '/c', 'start_cambridge.bat'], cwd=GAME, env=dict(os.environ, THV_CHROME=CHROME), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', bufsize=1, creationflags=subprocess.CREATE_NEW_CONSOLE)
        threading.Thread(target=self.read, daemon=True).start()
    def read(self):
        for l in self.p.stdout: self.lines.append(l.rstrip()); say('  |', re.sub(r'#launch=\S+', '#launch=...', l.rstrip()))
    def type(self, t): self.p.stdin.write(t + '\n'); self.p.stdin.flush()
    def wait(self, pat, sec):
        t = time.time()
        while time.time() - t < sec:
            for l in list(self.lines):
                m = re.search(pat, l)
                if m: return m
            time.sleep(.5)


def answer(q, c, k):
    f = c['format']; put = "(e,v)=>{e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}"
    if f in ('choice', 'causal', 'poll'): q.click(f'[data-option] >> nth={k % len(c["options"])}') if q.locator('[data-option]').count() else q.keyboard.press(str(k % len(c['options']) + 1))
    elif f == 'estimate': q.eval_on_selector('#est', put, 35 + 20 * k)
    elif f == 'forecast': q.keyboard.press(str(k % 2 + 1)); q.eval_on_selector('#fc', put, 80)
    elif f == 'rank': q.click('[data-rank="0"][data-dir="1"]')
    if c.get('mirror'): q.eval_on_selector('#guess', put, 35 + 20 * k)   # the second half of the answer: a guess at the room
    if c.get('own') and q.locator('#own-note, .own-note input').count(): q.locator('.own-note input').first.fill(['Late fee', 'League table', 'Badge check', 'Open plan'][k])


def picture(q, name):
    """A small picture of a screen, written into the log."""
    say(f'PICTURE {name} ' + base64.b64encode(q.screenshot(type='jpeg', quality=45)).decode())


def size(name, what, q):
    """How large the text of a laptop screen came out, against the window. The screen tries sizes from 1.2 down until everything fits."""
    if name == 'iphone': return   # a phone keeps the ordinary text sizes
    k = q.evaluate("() => parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--u')) / Math.min(innerWidth / 100, innerHeight / 50)")
    if not k or k < .75: fails.append(f'{name} {what}: text at {k or 0:.2f}'); say('FAIL', name, what, f'text at {k or 0:.2f} of its size')


def play(w, port, join, code, since):
    with sync_playwright() as p:
        g, d = pages(p, since); errors = []; check(bool(g), 'the show fills the projector and the private screen stands on the laptop, by themselves'); g.on('pageerror', lambda e: errors.append('show ' + str(e))); d.on('pageerror', lambda e: errors.append('private ' + str(e)))
        room = []
        for k, (name, b) in enumerate((('edge', p.chromium.launch(channel='msedge')), ('firefox', p.firefox.launch()), ('webkit', p.webkit.launch()), ('iphone', p.webkit.launch()))):
            q = b.new_context(**p.devices['iPhone 13'], accept_downloads=True).new_page() if name == 'iphone' else b.new_page(viewport={'width': 1440, 'height': 760} if name != 'webkit' else {'width': 1440, 'height': 790}, accept_downloads=True); q.on('pageerror', lambda e, n=name: errors.append(n + ' ' + str(e)))
            t = time.time(); net = []   # what the join page asked for and what came back, printed only when a join fails
            for ev in ('request', 'response', 'requestfailed'): q.on(ev, lambda r, ev=ev, t=t, net=net: net.append(f'{time.time() - t:.1f} {ev} {r.url[:60]} {getattr(r, "status", "") if ev == "response" else (r.failure or "") if ev == "requestfailed" else ""}'))
            for go in (1, 2):   # a second try is what a student would do. The log keeps the screen of the first
                q.goto(join, timeout=60000)
                if code: q.click('#c'); q.keyboard.type(code.lower(), delay=90)   # as a person types: all five at once lost the first letter in WebKit before the field was ready
                try: q.wait_for_selector('.room-wait', timeout=40000); break
                except Exception:
                    say(name, 'try', go, 'is still at', q.url.split('/?')[0], '|', q.inner_text('body')[:300].replace('\n', ' / ')); picture(q, f'{name}_join_{go}')
                    names('hang'); say(name, 'network:', ' ; '.join(net[-30:]))
                    for u in (join, 'https://ntfy.sh/v1/health', *('https://' + re.sub('^https://', '', h) + '/api/health' for h in LINKS)):   # which address does this browser not reach
                        try: say(name, 'reaches', u[:70], q.evaluate("async u => { const t = Date.now(); try { await fetch(u, { mode: 'no-cors', cache: 'no-store', signal: AbortSignal.timeout(9000) }); return 'yes ' + (Date.now() - t) } catch (e) { return 'NO ' + e + ' ' + (Date.now() - t) } }", u))
                        except Exception as e: say(name, 'reaches', u[:70], str(e)[:200])
                    if go == 2: raise
            say(name, f'joined after {time.time() - t:.1f} s at', q.url.split('/?')[0])
            if q.locator('#room-name-in').count(): q.fill('#room-name-in', name.title()); q.keyboard.press('Enter')
            room.append((name, q))
        slow = []
        for k in range(12):   # a class has a dozen Macs and iPhones: each of these is a fresh browser that has never been here
            b = p.webkit.launch(); q = b.new_page(viewport={'width': 1440, 'height': 790}); t = time.time(); net = []
            for ev in ('request', 'response', 'requestfailed'): q.on(ev, lambda r, ev=ev, t=t, net=net: net.append(f'{time.time() - t:.1f} {ev} {r.url[:60]} {getattr(r, "status", "") if ev == "response" else (r.failure or "") if ev == "requestfailed" else ""}'))
            q.goto(join, timeout=60000)
            if code: q.click('#c'); q.keyboard.type(code.lower(), delay=90)
            try: q.wait_for_selector('.room-wait', timeout=25000)
            except Exception: slow.append(k); say('webkit', k, 'did not get in |', ' ; '.join(net[-30:]))
            say('webkit', k, f'{time.time() - t:.1f} s'); b.close()
        check(not slow, f'twelve fresh WebKit browsers got in, {len(slow)} did not')
        if JOIN_ONLY: return w
        urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/api/rooms/{code}/join', data=b'{}', headers={'Content-Type': 'application/json'})).read()   # a fifth person: from five on, a class that was cut off is carried on
        seen, shown, cut = [], [], 0
        for n in range(80):
            st = g.evaluate('({...show.steps[show.at]})'); seen.append(st['name'])
            if st['kind'] == 'open':
                c = cl.CHALLENGES[st['id']]
                for k, (name, q) in enumerate(room):
                    try:
                        q.wait_for_selector('#lock-btn', timeout=15000); q.wait_for_timeout(250); size(name, st['id'] + ' question', q); q.screenshot(path=str(OUT / f'{len(seen):02d}_{name}_a.png')); answer(q, c, k); q.click('#lock-btn', timeout=5000); q.wait_for_selector('text=Your answer is in', timeout=15000)
                        q.wait_for_timeout(200); q.screenshot(path=str(OUT / f'{len(seen):02d}_{name}_b.png'))
                        size(name, st['id'], q); wide = q.evaluate('document.documentElement.scrollWidth > innerWidth + 1'); wide and fails.append(f'{name} {st["id"]}: wider than the window')
                    except Exception as e: check(False, f'{name} {st["id"]}: {str(e)[:300]}'); q.screenshot(path=str(OUT / f'{len(seen):02d}_{name}_fail.png'))
            elif st['kind'] in ('reveal', 'results', 'spot', 'all'):
                g.wait_for_timeout(2600)
                for name, q in room: size(name, st['name'], q); q.screenshot(path=str(OUT / f'{len(seen):02d}_{name}_r.png'))
                if len(shown) < 5: k = len(shown); shown.append(k); picture(*[(g, 'projector'), (room[2][1], 'webkit'), (room[1][1], 'firefox'), (d, 'private'), (room[0][1], 'edge')][k])
                g.screenshot(path=str(OUT / f'{len(seen):02d}_projector.png'))
            if st['name'] == 'Page 3':   # the buttons of a clicker, and a hand on the black window
                g.evaluate('window.mark = 1'); g.keyboard.press('F5'); g.evaluate('document.exitFullscreen()'); g.wait_for_timeout(2500); check(g.evaluate('!!document.fullscreenElement && window.mark === 1'), 'the show takes the full screen back by itself')
                sent = ctrl_c(w.p.pid); time.sleep(4); w.type('x'); check(sent and w.p.poll() is None and json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=5)) is not None, 'Ctrl+C in the black window ends nothing')
            if st['name'] == 'Page 9':   # the network of the building goes away for two minutes while the show goes on
                t = time.time(); block(True); g.keyboard.press('PageDown'); g.wait_for_timeout(1500); nxt = g.evaluate('show.steps[show.at].kind'); check(nxt == 'open', f'without a network the show goes on ({nxt})')
                try: d.wait_for_function("() => /No way in yet/.test(document.querySelector('#way').innerText)", timeout=240000); say(f'the private screen says so after {time.time() - t:.0f} s')
                except Exception: check(False, 'the private screen says that there is no way in: ' + d.inner_text('#way'))
                picture(d, 'private_without_a_network'); block(False); t = time.time()
                for name, q in room:
                    try: q.wait_for_selector('#lock-btn', timeout=180000); say(name, f'is back {time.time() - t:.0f} s after the network')
                    except Exception: check(False, f'{name} did not come back after the network: {q.inner_text("body")[:200]}'); picture(q, f'{name}_no_network')
                continue
            if st['name'] == 'Page 12':   # the game server stands still
                t = time.time(); had = len(w.lines); ids = freeze(); ok = bool(ids)
                while ok and time.time() - t < 90 and not any('restarted by itself' in l for l in w.lines[had:]): time.sleep(1)
                check(ok and any('restarted by itself' in l for l in w.lines[had:]), f'a game server that stands still is replaced after {time.time() - t:.0f} s'); time.sleep(5)
            if st['name'] == 'Page 15' and not cut:   # after the results, with a page and a question to come, the black window is closed and the launcher is double-clicked again
                cut = time.time(); at = g.evaluate('show.at'); g.wait_for_timeout(6000); pull_the_plug(); w = Window(); check(bool(w.wait('carries on with the same code', 60)), 'the class that was cut off carries on'); w.wait('READY', 60); g, d = pages(p, cut)
                now = g and g.evaluate('show.at'); check(now == at, f'the show stands where it stood ({now} of {at})'); m = w.wait(r'Join at:\s+(\S+)\s+Code: (\S+)', 120); check(m and m.group(2) == code, 'the same code'); say(f'back after {time.time() - cut:.0f} s')
                for name, q in room:
                    try: q.wait_for_function("() => { const c = document.querySelector('#room-conn') || document.querySelector('#room-live'); return !/Reconnecting/.test(document.body.innerText) }", timeout=150000); say(name, f'is back after {time.time() - cut:.0f} s')
                    except Exception as e: check(False, f'{name} did not come back: {q.inner_text("body")[:200]}'); picture(q, f'{name}_lost')
            at = g.evaluate('show.at'); t = time.time()
            while g.evaluate('show.at') == at and time.time() - t < 14: g.keyboard.press('PageDown'); g.wait_for_timeout(250)
            if g.evaluate('show.at') == at: break
        say(len(seen), 'steps, last:', seen[-1]); check(seen[-1] == 'Page 17', 'the clicker alone reached page 17')
        picture(room[3][1], 'iphone')
        for name, q in room:
            try:
                with q.expect_download(timeout=15000) as dl: q.click('[data-act=save-class]')
                dl.value.save_as(str(OUT / f'keep_{name}.html')); t = (OUT / f'keep_{name}.html').read_text(encoding='utf-8'); check('Before your next launch' in t and len(t) > 2000, f'{name}: the page to keep')
            except Exception as e: check(False, f'{name}: the page to keep, {str(e)[:200]}')
            with q.expect_download(timeout=15000) as dl: q.click('[data-act=remind-class]')
            check(dl.value.suggested_filename.endswith('.ics'), f'{name}: the reminder')
        d.screenshot(path=str(OUT / 'private.png')); check(not errors, 'no page errors ' + ' / '.join(errors[:5])); check(bool(cut), 'the class was cut off once')
    return w


def main():
    double_click(); JOIN_ONLY or hiccups()
    before = set(pathlib.Path(os.environ['TEMP']).glob('thv_data_*')); w = Window(); check(bool(w.wait('READY', 240)), 'READY'); time.sleep(5); link = chrome_link(); check(bool(link), 'Chrome opened on the show')
    m = w.wait(r'Join at:\s+(\S+)\s+Code: (\S+)', 75); check(bool(m), 'the short address ' + (m.group(0).strip() if m else ''))
    port = re.search(r':(\d+)/show', link or ':8502/show').group(1)
    both, t = [], time.time()   # the second link, which goes over TCP while the first uses QUIC
    while len(both) < 2 and time.time() - t < 60:
        time.sleep(2); d = json.loads(base64.urlsafe_b64decode((link or '#launch=e30').split('#launch=')[1] + '=='))
        try: both = json.load(urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/api/rooms/{d["code"]}', headers={'X-Instructor-Key': d['secret']}), timeout=5)).get('links', [])
        except (OSError, KeyError) as e: say('links', e)
    LINKS[:] = both; names('start'); ways = ps("Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'cloudflared.exe' } | ForEach-Object { $_.CommandLine }"); check(len(both) == 2, f'a second link stands by ({len(both)} links, {ways.count("http2")} over TCP)')   # the other protocol is asked first. When it stays silent, a second link over the same one is better than none
    q, t = Window(), time.time(); check(bool(q.wait('already running', 30)), 'a second double-click only brings the show back'); q.p.wait(30)
    m = m or w.wait(r'Join link:\s+(\S+)()', 5); join, code = 'https://' + m.group(1), m.group(2)
    try: w = play(w, port, join, code, t)
    except Exception as e: check(False, 'the class: ' + str(e)[:900])
    if JOIN_ONLY: return
    w.type('test'); w.wait(r'laptops joined and answered', 200); r = [l for l in w.lines if 'laptops joined' in l or 'link is ready for the room' in l]; check(len(r) == 2, 'test: ' + ' '.join(r))
    w.type('rehearse'); check(bool(w.wait('REHEARSAL', 30)), 'rehearse'); time.sleep(3)
    w.type('quit'); w.type(''); check(bool(w.wait('removing the temporary answers folder', 30)), 'quit'); time.sleep(12)
    kept = list((GAME.parent / 'class records').glob('Class *.html')); check(bool(kept) and 'The fixes they named' in kept[-1].read_text(encoding='utf-8'), 'the page about the class is kept')
    check(not (set(pathlib.Path(os.environ['TEMP']).glob('thv_data_*')) - before), 'the answers folder is gone')
    left = ps("Get-Process cloudflared, chrome -ErrorAction SilentlyContinue").strip(); check(not left, 'nothing keeps running ' + left[:200])


try: main()
finally: block(False); close_all()
say('FAILED: ' + ' | '.join(fails) if fails else 'ALL GOOD'); sys.exit(bool(fails))
