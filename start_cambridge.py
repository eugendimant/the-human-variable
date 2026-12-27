"""One-click start for the Cambridge live class (Windows: double-click start_cambridge.bat).

Starts the server on this laptop with a passcode made up at launch, opens a free Cloudflare
quick tunnel (no account), creates the class session and opens the instructor console at the
public address, so the join link, QR code and room code on screen work from any laptop.
Type quit and press Enter to stop everything and remove the temporary answers folder. Ctrl+C does nothing on Windows, so a copied line never ends a class. Closing the window with its X also stops the
server and the tunnel, but Windows then skips the clean-up, so the folder stays in the temporary folder until the next launch removes it.
"""
from __future__ import annotations
import base64, json, os, platform, queue, random, re, secrets, shlex, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request, webbrowser
from pathlib import Path

from shortlink import publish

ROOT = Path(__file__).resolve().parent
PRESET = 'cambridge-emba-2027'
TITLE = 'Cambridge Judge EMBA'
BIN = ROOT / '.cloudflared'
RELEASE = 'https://github.com/cloudflare/cloudflared/releases/latest/download/'
URL_RE = re.compile(r'https://[a-z0-9-]+\.trycloudflare\.com')


def say(msg: str) -> None:
    print(msg, flush=True)


def find_chrome() -> str | None:
    """Google Chrome when this computer has it, so the console opens where the presenter wants it; None otherwise."""
    if os.name == 'nt':
        for env in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA'):
            base = os.environ.get(env)
            if base and (Path(base) / 'Google/Chrome/Application/chrome.exe').exists(): return str(Path(base) / 'Google/Chrome/Application/chrome.exe')
        return None
    mac = Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    if mac.exists(): return str(mac)
    return shutil.which('google-chrome') or shutil.which('google-chrome-stable')


NO_CHROME = ('Chrome is not installed, so the console opened in the default browser. If that is Edge, close this window, install Chrome and double-click again. '
             'Copying the address does not work.')


def open_console(url: str) -> None:
    """Open the console in Chrome when it is installed, otherwise in the default browser (Edge on most Windows laptops) and say what to do about it."""
    chrome = find_chrome()
    if chrome:
        try:
            subprocess.Popen([chrome, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return
        except OSError: pass
    say(NO_CHROME)
    webbrowser.open(url)


def two_screens(done: list = []) -> None:
    """Windows: a projector that shows the same picture as the laptop becomes a second screen, as with Windows key + P and Extend. Done once, so it never argues with the presenter. With one screen nothing happens."""
    if os.name != 'nt' or done: return
    try:
        import ctypes
        u, paths, modes = ctypes.windll.user32, ctypes.c_uint32(), ctypes.c_uint32()
        if u.GetSystemMetrics(80) == 1 and u.GetDisplayConfigBufferSizes(2, ctypes.byref(paths), ctypes.byref(modes)) == 0 and paths.value > 1:   # one picture on two screens
            done.append(1); u.SetDisplayConfig(0, None, 0, None, 0x80 | 0x4); time.sleep(3)
    except Exception: done.append(1)


class Show:
    """The window with the slides and the game, in a Chrome of its own: no other tabs, no notices, and with the leave to put itself on the projector and the private screen on the laptop.
    There is only ever one: opening it again closes the one before, and it comes back at the same place."""
    FLAGS = ['--no-first-run', '--no-default-browser-check', '--disable-search-engine-choice-screen', '--hide-crash-restore-bubble', '--disable-popup-blocking', '--disable-features=Translate',
             '--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding']

    def __init__(self, folder: Path): self.folder, self.p, self.url, self.opened, self.again = folder, None, '', 0.0, []

    def open(self, url: str) -> None:
        chrome = find_chrome(); self.close(); self.clear(); self.url, self.opened = url, time.time()
        if not chrome or '/show#' not in url: return open_console(url)
        two_screens(); prefs = self.folder / 'Default' / 'Preferences'
        try:
            if not prefs.exists():
                here = {f'http://127.0.0.1:{n},*': {'setting': 1} for n in range(8502, 8552)}
                prefs.parent.mkdir(parents=True, exist_ok=True); prefs.write_text(json.dumps({'profile': {'content_settings': {'exceptions': {'window_placement': here, 'automatic_fullscreen': here}}}}), encoding='utf-8')
            self.p = subprocess.Popen([chrome, *self.FLAGS, *shlex.split(os.environ.get('THV_CHROME', '')), f'--user-data-dir={self.folder}', f'--app={url}'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError: self.p = None; open_console(url)

    def close(self) -> None:
        """Ask first, so that Chrome writes down where the show stands."""
        p, self.p = self.p, None
        if not p or p.poll() is not None: return
        if os.name == 'nt': subprocess.run(['taskkill', '/PID', str(p.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else: p.terminate()
        try: p.wait(4)
        except subprocess.TimeoutExpired:
            p.kill()
            try: p.wait(4)
            except subprocess.TimeoutExpired: pass

    def clear(self) -> None:
        """After a closed black window the show of before still stands there, in a Chrome that nobody looks after. Only a Chrome with this very folder is stopped."""
        if self.p or not self.folder.exists(): return
        name = self.folder.parent.name
        cmd = ['pkill', '-f', name] if os.name != 'nt' else ['powershell', '-NoProfile', '-Command', "Get-CimInstance Win32_Process -Filter \"name='chrome.exe'\" | Where-Object { $_.CommandLine -like '*" + name + "*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"]
        try: subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15); time.sleep(.5)
        except (OSError, subprocess.SubprocessError): pass

    def gone(self, now: float) -> bool:
        """True when the window was closed or Chrome stopped. After four times in a minute it stays closed."""
        if not self.p or self.p.poll() is None: return False
        self.p = None
        self.again = [t for t in self.again if now - t < 60] + [now]; return len(self.again) < 4


def build_id() -> str:
    """"<number in VERSION> <short commit hash>", so the day-before check can tell the copies apart. The hash comes from git when this folder is
    a checkout. In a zip it comes from the BUILD file, which git fills with the commit hash when GitHub or `git archive` makes the zip
    (the `$Format:%h$` line, see .gitattributes). A copy where neither works prints the number alone."""
    try: version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip() or 'unknown'
    except OSError: version = 'unknown'
    short = None
    try:
        out = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, text=True, timeout=5)
        if out.returncode == 0 and re.fullmatch(r'[0-9a-f]{4,40}', out.stdout.strip()): short = out.stdout.strip()
    except (OSError, subprocess.SubprocessError): pass
    if short is None:
        try:
            text = (ROOT / 'BUILD').read_text(encoding='utf-8').strip()
            if re.fullmatch(r'[0-9a-f]{4,40}', text): short = text
        except OSError: pass
    if short is None: short = git_head_short(ROOT)   # git is missing, or refuses a shared drive, and BUILD still holds the unexpanded line (loop 13)
    return f'{version} {short}' if short else version


def git_head_short(root: Path) -> str | None:
    """The first 7 characters of the commit in .git/HEAD, read as plain files: a detached HEAD holds the hash itself, a branch names a ref file
    or a line in packed-refs. None when this folder is not a checkout or the files cannot be read."""
    try:
        git = root / '.git'
        if git.is_file():   # a worktree or submodule: ".git" holds "gitdir: <path>"
            m = re.match(r'gitdir:\s*(.+)', git.read_text(encoding='utf-8').strip())
            if not m: return None
            git = (root / m.group(1).strip()).resolve()
        head = (git / 'HEAD').read_text(encoding='utf-8').strip()
        if re.fullmatch(r'[0-9a-f]{40}', head): return head[:7]
        m = re.fullmatch(r'ref:\s*(\S+)', head)
        if not m: return None
        ref = m.group(1)
        try:
            val = (git / ref).read_text(encoding='utf-8').strip()
            if re.fullmatch(r'[0-9a-f]{40}', val): return val[:7]
        except OSError: pass
        for line in (git / 'packed-refs').read_text(encoding='utf-8').splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[1] == ref and re.fullmatch(r'[0-9a-f]{40}', parts[0]): return parts[0][:7]
    except (OSError, UnicodeDecodeError): pass
    return None


STALE_DATA_HOURS = 3.0   # a thv_data_ folder untouched for this long belongs to an earlier launch


def clean_stale_data_dirs(hours: float = STALE_DATA_HOURS, base: Path | None = None) -> int:
    """Remove thv_data_ folders that earlier launches left in the temporary folder (a window closed with its X skips the clean-up). Only folders whose newest
    file is older than `hours` go, so a launch that is still running is never touched. Returns how many were removed; never raises."""
    root, removed, limit = Path(base or tempfile.gettempdir()), 0, time.time() - hours * 3600
    try: found = [d for d in root.glob('thv_data_*') if d.is_dir() and not d.is_symlink()]
    except OSError: return 0
    for d in found:
        try:
            newest = max([d.stat().st_mtime] + [f.stat().st_mtime for f in d.rglob('*')])
            if newest < limit: shutil.rmtree(d, ignore_errors=True); removed += not d.exists()
        except OSError: continue
    return removed


def fresh_data_dir(root: Path = ROOT) -> Path:
    """A new empty folder in the system's temporary location, never inside the game folder. The answers database and its -wal and -shm files go
    there, so a Dropbox or OneDrive folder never syncs, locks or uploads them while the class is running. Raises SystemExit if the folder would sit inside `root`."""
    d = Path(tempfile.mkdtemp(prefix='thv_data_')).resolve()
    if d == root.resolve() or root.resolve() in d.parents:
        shutil.rmtree(d, ignore_errors=True)
        raise SystemExit('The temporary folder is inside the game folder. Set the TEMP environment variable to a folder outside it and double-click again.')
    return d


class Seat:
    """A small file in the answers folder that says which class runs there. A second double-click finds it and opens the show of the running class instead of starting another one,
    and a launch after a closed window or a restarted laptop finds the class that was interrupted."""
    ALIVE, RESUME = 6.0, 45 * 60   # seconds since the last sign of life: running, and worth carrying on

    def __init__(self, folder: Path): self.file, self.d = folder / 'class.json', {}

    def save(self, **d) -> None:
        self.d.update(d); tmp = self.file.with_suffix('.tmp')
        try: tmp.write_text(json.dumps(self.d), encoding='utf-8'); tmp.replace(self.file)
        except OSError: pass

    def beat(self) -> None:
        try: os.utime(self.file)
        except OSError: pass

    def moves(self) -> bool:
        """A class that runs gives a sign every two seconds. One whose window was closed a moment ago does not."""
        def last():
            try: return self.file.stat().st_mtime
            except OSError: return 0
        t0, end = last(), time.time() + self.ALIVE
        while time.time() < end:
            if last() > t0: return True
            time.sleep(.3)
        return False

    def asked(self) -> bool:
        """A second double-click has asked for the show."""
        f = self.file.with_name('open')
        if not f.exists(): return False
        try: f.unlink()
        except OSError: pass
        return True

    @classmethod
    def found(cls, now: float) -> list:
        """Every class in the temporary folder with its age in seconds, the newest first."""
        out = []
        for f in Path(tempfile.gettempdir()).glob('thv_data_*/class.json'):
            try: s = cls(f.parent); s.d = json.loads(f.read_text(encoding='utf-8')); out.append((now - f.stat().st_mtime, s))
            except (OSError, ValueError): continue
        return sorted(out, key=lambda x: x[0])


class Pulse:
    """Whether the game server still answers. One that runs without answering three times in a row is taken for lost."""
    def __init__(self, url: str, gap: float = 5): self.url, self.gap, self.next, self.missed = url, gap, time.time() + gap, 0

    def lost(self, now: float) -> bool:
        if now < self.next: return False
        self.missed = 0 if get_ok(self.url, .1) else self.missed + 1; self.next = time.time() + (self.gap if not self.missed else 0)
        if self.missed < 3: return False
        self.missed = 0; return True


def finished(folder: Path) -> bool:
    """The closing page is up (show.js says so): a show that is closed now stays closed. The results come earlier, and pages and a question follow them."""
    try: return json.loads((folder / 'show.json').read_text(encoding='utf-8')).get('end') is True
    except (OSError, ValueError, AttributeError): return False


def carry_on(port: int, old: dict, folder: Path) -> bool:
    """Is the interrupted class worth carrying on? Five people or more have joined and the closing page is not up yet. A test with one phone and a rehearsal always start afresh."""
    if old.get('kind') != 'Class' or not old.get('session'): return False
    try:
        q = urllib.request.Request(f"http://127.0.0.1:{port}/api/rooms/{old['session']['code']}", headers={'X-Instructor-Key': old['session']['secret']})
        with urllib.request.urlopen(q, timeout=5) as r: d = json.load(r)
    except (OSError, ValueError, KeyError): return False
    return d.get('participants', 0) >= 5 and not finished(folder)


def find_deck(root: Path = ROOT) -> Path | None:
    """The slides for the one-window show: the newest *_live.html in the game's own slides folder (the update copies them there) or beside the game folder.
    They are never part of the repository. None when there are none, and then the console opens as before."""
    for d in (root / 'slides', root.parent, root.parent / '2 The Human Variable'):
        try: found = sorted(d.glob('*_live.html'), key=lambda f: f.stat().st_mtime)
        except OSError: found = []
        if found: return found[-1]
    return None


def server_env(passcode: str, port: int, data_dir: Path) -> dict:
    """The environment of the game server: loopback only, this launch's passcode and port, and the data folder outside the game folder."""
    return dict(os.environ, HOST='127.0.0.1', PORT=str(port), THV_INSTRUCTOR_PASSCODE=passcode, THV_DATA_DIR=str(data_dir), THV_SHOW_DECK=str(find_deck() or ''), THV_SPARE_LINKS='1', THV_QUIET='1')


def free_port(start: int = 8502) -> int:
    for port in range(start, start + 50):
        with socket.socket() as s:
            if os.name != 'nt': s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # connections of the class before that are still closing do not count
            try: s.bind(('127.0.0.1', port)); return port
            except OSError: continue
    raise SystemExit('No free port between 8502 and 8551.')


def asset_name() -> str:
    """The official cloudflared release file for this computer."""
    system, machine = platform.system().lower(), platform.machine().lower()
    if system == 'windows': return 'cloudflared-windows-amd64.exe'   # also runs on Windows on ARM
    arch = 'arm64' if machine in ('arm64', 'aarch64') else 'amd64'
    if system == 'darwin': return f'cloudflared-darwin-{arch}.tgz'
    return f'cloudflared-linux-{arch}'


def cloudflared() -> str:
    """cloudflared on PATH, or a copy downloaded once from the official GitHub release."""
    found = shutil.which('cloudflared')
    if found: return found
    exe = BIN / ('cloudflared.exe' if os.name == 'nt' else 'cloudflared')
    if exe.exists(): return str(exe)
    BIN.mkdir(exist_ok=True)
    name = asset_name()
    say('Downloading cloudflared once (about 55 MB) from github.com/cloudflare ...')
    tmp = BIN / (name + '.part')
    try:
        socket.setdefaulttimeout(60)   # a stalled download ends in a plain message instead of waiting for ever
        urllib.request.urlretrieve(RELEASE + name, tmp)
    except OSError as e:
        raise SystemExit(f'The download did not finish ({e}). Check the internet connection.')
    finally:
        socket.setdefaulttimeout(None)
    if name.endswith('.tgz'):
        import tarfile
        with tarfile.open(tmp) as t: t.extract('cloudflared', BIN, filter='data')
        tmp.unlink()
    else:
        tmp.replace(exe)
    if os.name != 'nt': exe.chmod(0o755)
    return str(exe)


def tunnel_url(lines, timeout: float = 90) -> str:
    """The https://....trycloudflare.com address cloudflared prints while it starts.
    A reader thread hands the lines over, so a silent cloudflared still ends in a plain message after `timeout` seconds.
    The thread keeps reading afterwards, so cloudflared never blocks on a full pipe."""
    q, seen, end = queue.Queue(), [], time.time() + timeout
    def pump():
        for line in lines: q.put(line)
        q.put(None)
    threading.Thread(target=pump, daemon=True).start()
    while True:
        try: line = q.get(timeout=max(0.0, end - time.time()))
        except queue.Empty:
            raise SystemExit(f'Cloudflare did not answer in {round(timeout)} seconds. Check the internet connection.\n' + '\n'.join(seen[-5:]))
        if line is None: break
        m = URL_RE.search(line)
        if m and m.group(0) != 'https://api.trycloudflare.com': return m.group(0)
        seen.append(line.rstrip())
    raise SystemExit('Cloudflare did not give a public link. Check the internet connection.\n' + '\n'.join(seen[-5:]))


def keep_awake() -> None:
    """Windows: no sleep and no screen-off while this window is open (the class link stops if the laptop sleeps)."""
    if os.name == 'nt':
        try: import ctypes; ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001 | 0x00000002)
        except Exception: pass


def disable_quick_edit() -> None:
    """Windows console: a click in the black window starts QuickEdit text selection, which pauses the program and swallows the next Enter.
    Clearing the flag makes the click harmless, so the first Enter reopens the console. Guarded: it does nothing off Windows and never raises."""
    if os.name != 'nt': return
    try:
        import ctypes
        k = ctypes.windll.kernel32; h = k.GetStdHandle(-10)   # standard input
        mode = ctypes.c_uint32()
        if h in (0, -1, None) or not k.GetConsoleMode(h, ctypes.byref(mode)): return   # no console attached (a redirected run)
        k.SetConsoleMode(h, (mode.value & ~0x0040) | 0x0080)   # clear ENABLE_QUICK_EDIT_MODE, set ENABLE_EXTENDED_FLAGS
    except Exception: pass


def ignore_ctrl_c() -> None:
    """Windows: Ctrl+C in the black window, the usual way to copy a line, does not end the class. The server and the tunnels inherit this. The way to end it is `quit`."""
    if os.name != 'nt': return
    try: import ctypes; ctypes.windll.kernel32.SetConsoleCtrlHandler(None, True)
    except Exception: pass


def get_ok(url: str, timeout: float) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                if r.status == 200: return True
        except Exception: pass
        time.sleep(1)
    return False


def create_session(port: int, passcode: str) -> dict:
    req = urllib.request.Request(f'http://127.0.0.1:{port}/api/rooms', method='POST', headers={'Content-Type': 'application/json'},
                                 data=json.dumps({'title': TITLE, 'passcode': passcode, 'preset': PRESET}).encode())
    with urllib.request.urlopen(req, timeout=10) as r: session = json.load(r)
    return session


def join_lines(public: str, code: str, short: str) -> list:
    """What the black window says about the way in. The bare address of the public link leads into the class too, so it stands in when the short one does not work."""
    bare = public[len('https://'):]
    if not bare: return ['  No public link yet. A new try starts every few seconds, and the way in then appears on the projector.']
    return [f'  Join at:     {short}   Code: {code}'] if short else [f'  Join link:   {bare}', '  The short address does not answer. The projector shows this one until it does.']


def load_check(public: str, port: int, passcode: str, people: int = 40, seconds: float = 120) -> list:
    """What a full room does to the real public link: simulated laptops load the page, join a room of their own, ask for news as often as a real one and answer. A quarter reload halfway.
    The class session is not touched. Returns the lines for the black window."""
    from concurrent.futures import ThreadPoolExecutor
    local = f'http://127.0.0.1:{port}'; lat, bad = [], []
    def ask(base, path, data=None, who='', key=''):
        q = urllib.request.Request(base + path, data=None if data is None else json.dumps(data).encode(), headers={'Content-Type': 'application/json', 'X-Client-Id': who, 'X-Instructor-Key': key, 'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(q, timeout=30) as a: return a.read()
    room = json.loads(ask(local, '/api/rooms', {'title': 'Load check', 'passcode': passcode, 'preset': PRESET}, 'loadinst')); code = room['code']
    ask(local, f'/api/rooms/{code}/control', {'action': 'open', 'challenge': 'bz08'}, 'loadinst', room['secret']); end = time.time() + seconds
    def laptop(i):
        who, done = f'load{i}', False; time.sleep(i * min(20, seconds / 4) / people)   # a room joins over about twenty seconds
        def one(path, data=None):
            t = time.time()
            try: out = ask(public, path, data, who); lat.append(time.time() - t); return out
            except Exception as e: bad.append(f'{type(e).__name__} {getattr(e, "code", "")}'.strip())
        one('/?room=' + code); token = json.loads(one(f'/api/rooms/{code}/join', {}) or '{}').get('token', '')
        while time.time() < end:
            one(f'/api/rooms/{code}'); time.sleep(1.5)
            if not done and time.time() > end - seconds / 2: done = json.loads(one(f'/api/rooms/{code}/responses', {'token': token, 'answer': 90}) or '{}').get('accepted'); i % 4 or one('/?room=' + code)
        return bool(done)
    with ThreadPoolExecutor(people) as ex: got = sum(ex.map(laptop, range(people)))
    lat.sort(); slow = lat[int(len(lat) * .95)] if lat else 0
    out = [f'{got} of {people} laptops joined and answered. {len(lat)} requests, 95 in 100 within {slow:.1f} seconds, {len(bad)} failed.']
    return out + (['The link is ready for the room.'] if got == people and len(bad) <= len(lat) / 200 and slow < 3 else ['The link struggled. Type quit, double-click again and repeat the test.', *sorted(set(bad))[:3]])


def key_action(line: str):
    """What a line typed in the black window does: 'new' starts a fresh session, 'rehearse' starts one with thirty simulated students in it, 'test' sends forty simulated laptops through the public link, 'quit' ends the class, an empty line opens the show again, "console" opens the two-window spare, anything else is ignored."""
    word = line.strip().lower()
    return word if word in ('new', 'test', 'rehearse') else 'quit' if word == 'quit' else 'open' if word == '' else 'console' if word == 'console' else None


REOPEN_GAP = 5.0   # seconds: a second Enter inside this window is ignored, so a double press never opens two consoles


def reopen_ok(now: float, last: float, gap: float = REOPEN_GAP) -> bool:
    """True when enough time has passed since the console was last opened for another Enter to open it again."""
    return now - last >= gap


NO_WAY = 90   # seconds without any public link until the presenter hears what to do about it


def no_way_lines() -> list:
    """What the black window says when this building lets no public link out. The laptops in the room stay on its network, only this one changes."""
    return ['', 'NO WAY IN YET. This network holds the public link back. Put this laptop on your phone\'s hotspot. The way in then opens by itself, and no answer is lost.']


def tunnel_down_lines() -> list:
    """What the black window says when every public link has stopped. A new one is already being opened, and the server keeps the class and every answer."""
    return ['', 'THE PUBLIC LINK STOPPED. A new one opens by itself and its address appears on the projector. No answer has been lost.']


DIRECTORIES = ('https://cloudflare-dns.com/dns-query?type=A&name=', 'https://dns.google/resolve?type=A&name=')   # the public phone books of the internet, asked over an ordinary web address


def listed(host: str, opener=urllib.request.urlopen):
    """Whether the public directories know a new name: True, False, or None when none of them can be asked from here."""
    said = []
    for u in DIRECTORIES:
        try:
            with opener(urllib.request.Request(u + host, headers={'Accept': 'application/dns-json'}), timeout=5) as r: said.append(bool(json.load(r).get('Answer')))
        except (OSError, ValueError, AttributeError): pass
    return all(said) if said else None


def findable(url: str, patience: float = 45, pause: float = 3) -> bool:
    """Whether every computer in this building will find a new address. A network that is asked for a name before it exists remembers for minutes that it does not,
    and then some laptops in the room cannot join (seen on Windows on 26 December 2026, for Safari's engine). So the public directories are asked first, and this network only once they know the name.
    A name that this network misses all the same is given up, and another one takes its place."""
    host, end = url.split('://')[1].split('/')[0], time.time() + patience
    while (known := listed(host)) is False:
        if time.time() > end: return False
        time.sleep(pause)
    if known is None: time.sleep(pause)
    try: return bool(socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM))
    except OSError: return False


DIAL_GAP, DIAL_LIFE = 15, 60   # seconds until a silent try for a public link gets a second one beside it, and until it is given up


class Links:
    """The public addresses of one class. Two tunnels lead to the same server. The laptops know both and change over by themselves when one stops,
    and a new tunnel then takes its place. The projector shows the short address, which is the same in every class, and the code (shortlink.py)."""
    def __init__(self, exe: str, port: int, passcode: str):
        self.exe, self.port, self.passcode, self.tunnels, self.public, self.short, self.code, self.next_try, self.checked = exe, port, passcode, [], '', '', '', 0.0, 0.0
        self.past = []   # every address this class has had: a page that was opened at one of them may still ask
        self.left, self.next_left = [], 0.0   # the addresses that the short one leads to, and when they are due again
        self.lit, self.stuck = time.time(), False   # when a public link was last seen, and whether the presenter has been told that none gets out
        self.dials, self.heard, self.turn, self.dialed = [], queue.Queue(), 0, 0.0   # tries that have not answered yet, what they report, how many there have been, when the last one started

    def dial(self) -> None:
        """Start one try for a public link. It reports to `heard` once it answers or gives up. Every second try goes over TCP, for a network that lets no QUIC through."""
        tcp = bool(self.tunnels and not self.tunnels[0]['tcp']) != bool(self.turn % 2)   # the standby link takes the way that the first one does not
        way = ['--protocol', 'http2'] if tcp else []; self.turn += 1; self.dialed = time.time()
        p = subprocess.Popen([self.exe, 'tunnel', *way, '--no-autoupdate', '--url', f'http://127.0.0.1:{self.port}'],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', bufsize=1)
        t, there = {'p': p, 'url': '', 'bad': 0, 'tcp': tcp}, threading.Event(); self.dials.append(t)
        def lines():
            for line in iter(p.stdout.readline, ''):
                if 'Registered tunnel connection' in line: there.set()
                yield line
        def run():
            try:
                url = tunnel_url(lines(), DIAL_LIFE); there.wait(8)
                self.heard.put((t, url, '') if findable(url) and get_ok(url + '/api/health', DIAL_LIFE) else (t, '', 'The public link did not answer.'))
            except (SystemExit, OSError, ValueError) as e: self.heard.put((t, '', str(e)))
        threading.Thread(target=run, daemon=True).start()

    def open(self, wait: float = 0) -> str:
        """The address of a new tunnel, or '' when none has answered within `wait` seconds. The tries go on, and the next call asks after them.
        A try that is still silent after DIAL_GAP seconds gets a second one beside it, and the first that answers wins. Raises SystemExit with a plain message once every try has failed."""
        self.exe, end = self.exe or cloudflared(), time.time() + wait
        while True:
            if not self.dials or (len(self.dials) < 3 and time.time() - self.dialed >= DIAL_GAP): self.dial()
            due = min(end, self.dialed + DIAL_GAP) if len(self.dials) < 3 else end
            try: t, url, why = self.heard.get(timeout=max(.01, due - time.time()))
            except queue.Empty:
                if time.time() >= end: return ''
                continue
            if t not in self.dials: continue   # a try that was given up when another one won
            self.dials.remove(t)
            if url and url not in self.up():
                t['url'] = url; self.turn = 0; self.tunnels.append(t); self.public = self.public or url; self.past = ([url] + self.past)[:20]
                for d in self.dials: self.close(d)
                self.dials = []; return url
            self.close(t)
            if not self.dials: raise SystemExit(why or 'The same address came back.')

    def close(self, t: dict) -> None:
        if t in self.tunnels: self.tunnels.remove(t)
        if t['p'].poll() is None: t['p'].terminate()

    def up(self) -> list: return [t['url'] for t in self.tunnels if t['url'] and t['p'].poll() is None]

    def tell(self) -> None:
        """Hand the addresses to the game server on this laptop, which passes them to the laptops in the room and to the projector."""
        body = json.dumps({'passcode': self.passcode, 'all': self.up(), 'past': self.past, 'public': self.public, 'short': self.short, 'code': self.code, 'stuck': self.stuck}).encode()
        try: urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{self.port}/api/links', method='POST', headers={'Content-Type': 'application/json'}, data=body), timeout=5).read()
        except OSError: pass

    def shorten(self, now: float) -> None:
        """Leave today's addresses behind the short one: at the start, when they change and every hour. Until a try succeeds the projector shows an address that works.
        Everybody is sent to the first address, so that a closed tab, opened again, is the same person. Only a laptop that cannot find it takes the second."""
        if self.public not in self.up(): return
        both = [self.public] + [u for u in self.up() if u != self.public]; short = publish(self.code, both)
        if short: self.left, self.next_left = both, now + 3600
        else: self.next_left = now + 30
        self.short = short or (self.short if set(self.left) & set(self.up()) else '')

    def tend(self, now: float) -> list:
        """One look at the tunnels. Returns the lines to print, usually none."""
        said, moved = [], False
        if now - self.checked >= 15 and len(self.up()) > 1:   # a tunnel that runs but no longer answers is replaced, as long as the other one does answer
            self.checked = now
            for t in list(self.tunnels): t['bad'] = 0 if get_ok(t['url'] + '/api/health', 1) else t['bad'] + 1
            if any(t['bad'] == 0 for t in self.tunnels):
                for t in [t for t in self.tunnels if t['bad'] >= 3]: self.close(t)
        had, first = bool(self.tunnels), not self.public
        for t in [t for t in self.tunnels if t['p'].poll() is not None]: self.close(t)
        if had and not self.tunnels: said += tunnel_down_lines(); self.next_try = 0
        if len(self.tunnels) < 2 and now >= self.next_try:
            try:
                if self.open(): self.tell()
            except (SystemExit, OSError): self.next_try = time.time() + (5 if not self.tunnels else 60)
        if self.public not in self.up() and self.up():
            self.public = self.up()[0]; self.next_left = 0; moved = True
        if self.up() and now >= self.next_left:
            old = self.short; self.shorten(now)
            if self.short != old: self.tell()
            if self.short and not old and not first: said.append(join_lines(self.public, self.code, self.short)[0])
        if first and self.public: said += ['The public link is there.', *join_lines(self.public, self.code, self.short)]
        if any(t['bad'] < 3 for t in self.tunnels): self.lit = now
        if (now - self.lit > NO_WAY) != self.stuck:
            self.stuck = not self.stuck; self.tell()
            if self.stuck: said += no_way_lines()
        if moved:
            self.tell(); said += ['The class now runs over its second link. Laptops in the room changed over by themselves.'] + ([] if self.short else [f'  Join link for newcomers: {self.public[len("https://"):]}'])
        return said


NAMES = 'Helena James Marcus Priya Tom Wei Fatima Oliver Chloe Daniel Sofia Ravi Anna Kofi Lena Omar Grace Hugo Mei Paul Ines Karl Yara Ben'.split()
FIXES = [['League table of sales offices', 'List of late timesheets', 'Mail on missed deadlines', 'Dashboard of open tickets', 'Weekly ranking of branches', 'Notice on unwashed cups', 'Count of skipped checks'],
         ['Poster on respect', 'Thank-you note for reporting errors', 'Pledge on safety', 'Award for helping other teams', 'Letter from the chair', 'Code of conduct video'],
         ['Two signatures for every order', 'Badge check at every door', 'Fixed template for reports', 'Approval for every trip', 'Call recording', 'Mandatory weekly update'],
         ['Fee for late expenses', 'Charge for a missed booking', 'Parking fine', 'Penalty for late invoices', 'Fee for lost badges', 'Printing charge']]


def pretend(c: dict, before: dict, rnd: random.Random) -> dict:
    """One simulated student's answer to a decision, in the spread that a room would show."""
    f, n = c['format'], len(c.get('options') or [])
    if f == 'rank': return {'answer': rnd.sample(range(n), n)}
    if f == 'estimate': e = c['estimate']; lo, hi = e['min'], e['max']; return {'answer': int(min(hi, max(lo, 5 * round(rnd.gauss(lo + (hi - lo) * .5, (hi - lo) * .12) / 5))))}
    if f == 'forecast': return {'answer': rnd.choice([20, 30, 60, 70, 80, 90])}
    if c.get('mirror'): return {'answer': int(rnd.random() > .85), 'confidence': int(min(95, max(10, 5 * round(rnd.gauss(55, 18) / 5))))}
    if c.get('compare') in before and rnd.random() < .7: return {'answer': before[c['compare']]}
    a = rnd.randrange(n); return {'answer': a, 'note': rnd.choice(FIXES[a]) if c.get('own') and rnd.random() < .75 else ''}


def rehearse(port: int, code: str, stop: threading.Event, pace: float = 1.0) -> None:
    """Thirty simulated students for a rehearsal without a room: they join, and each answers every decision after ten seconds to a little over a minute."""
    rnd = random.Random(); base = f'http://127.0.0.1:{port}/api/rooms/{code}'
    def ask(path='', data=None, who='rehearsal'):
        q = urllib.request.Request(base + path, data=None if data is None else json.dumps(data).encode(), headers={'Content-Type': 'application/json', 'X-Client-Id': who})
        with urllib.request.urlopen(q, timeout=10) as r: return json.load(r)
    room, seen, due = [], None, []
    for i in range(30):
        if stop.wait(.25 * pace): return
        room.append({'who': f'rehearsal{i}', 'token': ask('/join', {'name': NAMES[i] if i < len(NAMES) else ''})['token'], 'said': {}})
    while not stop.wait(.5 * min(1, pace)):
        try:
            d = ask(); c = d.get('decision') or {}
            if d.get('phase') != 'open': seen, due = None, []; continue
            if seen != c['id']: seen = c['id']; due = [(time.time() + pace * rnd.triangular(8, 70, 25), p) for p in room]
            for t, p in [x for x in due if x[0] <= time.time()]:
                due.remove((t, p)); a = pretend(c, p['said'], rnd); p['said'][seen] = a['answer']; ask('/responses', {'token': p['token'], 'challenge': seen, **a}, p['who'])
        except urllib.error.HTTPError as e:
            if e.code == 404: return
        except (OSError, ValueError, KeyError): continue


class Record:
    """One page about the class for the presenter, kept beside the game folder: totals and the fixes people named, never who wrote them.
    It is written again while the class runs, so it is there however the class ends."""
    def __init__(self, port: int, session: dict, kind: str = 'Class', folder: Path | None = None):
        self.port, self.session, self.due, self.text = port, session, 0.0, ''
        self.path = (folder or ROOT.parent / 'class records') / f"{kind} {time.strftime('%Y-%m-%d %H.%M')} {session['code']}.html"

    def write(self, now: float, gap: float = 20) -> bool:
        """True once there is a page. Nothing is written before the first result is out."""
        if now < self.due: return bool(self.text)
        self.due = now + gap
        try:
            q = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/rooms/{self.session['code']}/report", headers={'X-Instructor-Key': self.session['secret']})
            with urllib.request.urlopen(q, timeout=5) as r: text = json.load(r)['html']
            if text and text != self.text:
                self.path.parent.mkdir(parents=True, exist_ok=True); self.path.write_text(text, encoding='utf-8'); self.text = text
        except (OSError, ValueError, KeyError): pass
        return bool(self.text)


def class_link(public: str, port: int, session: dict) -> str:
    """What opens at READY. With slides on this laptop: the one-window show, served to this laptop alone, which knows the public address the room joins at.
    Without slides: the instructor console at the public address, as before."""
    if find_deck() is None and public: return console_link(public, session)
    return console_link(f'http://127.0.0.1:{port}', dict(session, public=public), '/show' if find_deck() else '/classroom')


def ready_lines(build: str, show: bool) -> list:
    """What the black window says at READY."""
    if show:
        return [f'READY. Build {build}. The show is open. With a projector it fills the projector, and your private screen is on the laptop. The clicker runs the whole session.']
    return [f'READY. Build {build}. The instructor console is open in your browser. Click Projector view.']


def console_link(public: str, session: dict, page: str = '/classroom') -> str:
    """The page reads the session from the #launch= part and removes it from the address bar."""
    blob = base64.urlsafe_b64encode(json.dumps(session).encode()).decode().rstrip('=')
    return f'{public}{page}#launch={blob}'


RUNNING = 9   # how a second double-click ends: start_cambridge.bat then closes its window without a question
STOP = threading.Event()   # set by `quit`: the class ends, everything started here stops and the answers folder goes


def main() -> None:
    os.chdir(ROOT)
    ignore_ctrl_c(); disable_quick_edit()   # first, so a click in the black window during the 30 to 90 seconds before READY cannot pause the launcher
    if sys.version_info < (3, 10): raise SystemExit('This needs Python 3.10 or newer. Install it from https://www.python.org/downloads/ and double-click again.')
    passcode = secrets.token_urlsafe(9)   # made up at each launch, never written to the repository
    clean_stale_data_dirs()   # folders an earlier launch left behind when its window was closed with the X
    age, old = next(iter(Seat.found(time.time())), (9e9, None))
    if age < Seat.ALIVE and old.moves():   # a second double-click
        old.file.with_name('open').touch(); say('The class is already running. Its window comes to the front.'); time.sleep(4); raise SystemExit(RUNNING)
    old = old if age < Seat.RESUME and old.d.get('kind') == 'Class' and old.d.get('session') else None
    port = free_port(old.d['port']) if old else free_port()   # with the same port a show that is still open carries on
    data_dir = old.file.parent if old else fresh_data_dir()   # the answers database lives here, outside the game folder and any Dropbox sync; it is deleted when the launcher ends normally (quit)
    env = server_env(passcode, port, data_dir)
    STOP.clear(); links = None; seat = old or Seat(data_dir); before = dict(seat.d); seat.save(port=port); show = Show(data_dir / 'chrome')
    threading.Thread(target=lambda: [seat.beat() for _ in iter(lambda: STOP.wait(2), True)], daemon=True).start()
    serve = lambda: subprocess.Popen([sys.executable, '-m', 'server.app'], cwd=ROOT, env=env, stdin=subprocess.DEVNULL)   # its own keyboard would make a second server wait on Windows for the next key in this window
    ended = old is None   # an interrupted class is kept until it has ended
    try:
        say('Starting the game server on this laptop ...')
        server = serve()
        if not get_ok(f'http://127.0.0.1:{port}/api/health', 60): raise SystemExit('The game server did not start.')
        links = Links('', port, passcode); links.past = list(before.get('past', [])); same = carry_on(port, before, data_dir)
        if same: say(f"The class {before['session']['code']} was interrupted. It carries on with the same code and every answer. To start afresh instead, type new.")
        else: say('Opening the public link (Cloudflare, free, no account) ...')
        try: same or links.open(30) or say('The public link takes longer than usual. The slides open all the same.')   # an interrupted class shows its slides first, and tend() brings the link
        except (SystemExit, OSError) as e: say(f'{e}\nThe slides open all the same.')   # the talk never waits for the internet: tend() keeps trying
        def begin(kind: str = 'Class', s: dict | None = None) -> dict:
            s = s or create_session(port, passcode); seat.save(kind=kind, session=s, past=links.past); links.code, links.left, links.short = s['code'], [], ''; links.shorten(time.time()); links.tell()
            return dict(s, short=links.short) if links.short else s
        session = begin(s=before['session'] if same else None); seat.asked()
        show.open(class_link(links.public, port, session)); opened = time.time(); keep_awake(); disable_quick_edit()   # again: opening a browser can hand the console back its default mode
        say('')
        for line in ready_lines(build_id(), find_deck() is not None): say(line)
        for line in join_lines(links.public, session['code'], links.short): say(line)
        say('Show not where it should be? Press Enter here once. It opens again at the same place.')
        say('To practise, type rehearse. To start afresh, type new. To end the class, type quit.')
        say('Keep this window open during the class.')
        guests = threading.Event()   # set when the simulated students of a rehearsal should leave
        record = Record(port, session)
        def fresh(kind: str = 'Class'):
            nonlocal session, record
            guests.set(); record.write(time.time() + 60); session = begin(kind); record = Record(port, session, kind)
        def act(line: str) -> None:
            nonlocal opened, guests
            what = key_action(line)
            if what == 'quit': STOP.set(); return
            if what in ('new', 'rehearse'):
                fresh('Rehearsal' if what == 'rehearse' else 'Class'); say(f'New session {session["code"]}.')
                if what == 'new':
                    for ln in join_lines(links.public, session['code'], links.short): say(ln)
                else:
                    guests = threading.Event(); threading.Thread(target=rehearse, args=(port, session['code'], guests), daemon=True).start()
                    say('REHEARSAL. Thirty simulated students are joining. To go back to an empty class, type new.')
            elif what == 'test':
                say('Forty simulated laptops are using the public link. This takes two minutes.')
                try: [say(ln) for ln in load_check(links.public, port, passcode)]
                except Exception as e: say(f'The test could not run: {e}')
                return
            elif what is None: return   # a stray key and Enter does nothing
            elif not reopen_ok(time.time(), opened): say('The show was opened a moment ago. Wait 5 seconds, then press Enter again.'); return   # one press opens it; a second press must not open another
            now = dict(session, short=links.short) if links.short else session
            if what == 'console': open_console(console_link(links.public if links.up() else f'http://127.0.0.1:{port}', now))
            else: show.open(class_link(links.public, port, now))
            opened = time.time()
        def keys():
            try:
                while not STOP.is_set():
                    line = sys.stdin.readline()
                    if not line:   # Ctrl+C in a Windows window looks like the end of the keyboard and is not
                        if os.name != 'nt' or not sys.stdin.isatty(): return
                        STOP.wait(.5); continue
                    try: act(line)
                    except Exception as e: say(f'That did not work: {e}')   # the next press of Enter counts all the same
            except (OSError, ValueError): pass   # no keyboard (a test run): the console link is simply not offered again
        threading.Thread(target=keys, daemon=True).start()
        def tend():
            while not STOP.is_set():
                try:
                    for ln in links.tend(time.time()): say(ln)
                    if links.past != seat.d.get('past'): seat.save(past=list(links.past))
                    record.write(time.time())
                except Exception as e: say(f'Link check: {e}')
                STOP.wait(2)
        threading.Thread(target=tend, daemon=True).start()
        falls, pulse = [], Pulse(f'http://127.0.0.1:{port}/api/health'); ended = False
        while not STOP.is_set():   # whatever goes wrong in one round, the next one starts a second later. Only `quit` ends the class
            try:
                if server.poll() is None and pulse.lost(time.time()): say('The game server does not answer, so it is started again.'); server.kill(); server.wait(5)
                if server.poll() is not None:   # the answers are in a file, so a new server carries on where the old one stopped
                    falls = [t for t in falls if time.time() - t < 60] + [time.time()]
                    if len(falls) > 5: STOP.wait(10)   # the slides stay up meanwhile
                    server = serve()
                    if get_ok(f'http://127.0.0.1:{port}/api/health', 30): links.tell(); say('The game server restarted by itself. No answer has been lost.')
                two_screens(); asked, gone = seat.asked(), show.gone(time.time())
                again = gone and not finished(data_dir)
                if again: say('The show was closed, so it opens again. To end the class, type quit.')
                if asked or again: show.open(class_link(links.public, port, dict(session, short=links.short) if links.short else session)); opened = time.time()
            except Exception as e: say(f'Show check: {e}')
            STOP.wait(1)
        if record.write(time.time() + 60): say(f'What the room said is kept here: {record.path}')
        ended = True; say('Stopping the class and removing the temporary answers folder.')
    except KeyboardInterrupt: ended = True
    finally:
        STOP.set(); show.close()
        procs = [server] + ([t['p'] for t in links.tunnels + links.dials] if links else [])
        for p in procs:
            if p.poll() is None: p.terminate()
        for p in procs:
            try: p.wait(timeout=5)
            except Exception: pass
        if ended: shutil.rmtree(data_dir, ignore_errors=True)   # best effort: the server has stopped, so the database files can go


if __name__ == '__main__':
    main()
