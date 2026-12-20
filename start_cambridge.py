"""One-click start for the Cambridge live class (Windows: double-click start_cambridge.bat).

Starts the server on this laptop with a passcode made up at launch, opens a free Cloudflare
quick tunnel (no account), creates the class session and opens the instructor console at the
public address, so the join link, QR code and room code on screen work from any laptop.
Close this window to stop everything.
"""
from __future__ import annotations
import base64, json, os, platform, queue, re, secrets, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.parse, urllib.request, webbrowser
from pathlib import Path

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
    return f'{version} {short}' if short else version


def fresh_data_dir(root: Path = ROOT) -> Path:
    """A new empty folder in the system's temporary location, never inside the game folder. The answers database and its -wal and -shm files go
    there, so a Dropbox or OneDrive folder never syncs, locks or uploads them while the class is running. Raises SystemExit if the folder would sit inside `root`."""
    d = Path(tempfile.mkdtemp(prefix='thv_data_')).resolve()
    if d == root.resolve() or root.resolve() in d.parents:
        shutil.rmtree(d, ignore_errors=True)
        raise SystemExit('The temporary folder is inside the game folder. Set the TEMP environment variable to a folder outside it and double-click again.')
    return d


def server_env(passcode: str, port: int, data_dir: Path) -> dict:
    """The environment of the game server: loopback only, this launch's passcode and port, and the data folder outside the game folder."""
    return dict(os.environ, HOST='127.0.0.1', PORT=str(port), THV_INSTRUCTOR_PASSCODE=passcode, THV_DATA_DIR=str(data_dir))


def free_port(start: int = 8502) -> int:
    for port in range(start, start + 50):
        with socket.socket() as s:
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
        raise SystemExit(f'The download did not finish ({e}). Check the internet connection and double-click again.')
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
            raise SystemExit(f'Cloudflare did not answer in {round(timeout)} seconds. Check the internet connection, close this window and double-click again.\n' + '\n'.join(seen[-5:]))
        if line is None: break
        m = URL_RE.search(line)
        if m and m.group(0) != 'https://api.trycloudflare.com': return m.group(0)
        seen.append(line.rstrip())
    raise SystemExit('Cloudflare did not give a public link. Check the internet connection, close this window and double-click again.\n' + '\n'.join(seen[-5:]))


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


def get_ok(url: str, timeout: float) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                if r.status == 200: return True
        except Exception: pass
        time.sleep(1)
    return False


def interstitial(final_url: str, body: str, long_url: str) -> bool:
    """True when the page a short link ends on is a shortener's own preview or warning page and not the game.
    A person opening the link in a browser could see such a page where a server-side redirect check does not, so the final address must be on the
    tunnel host and the start of the page must carry no 'preview' notice from the shortener."""
    host = lambda u: urllib.parse.urlsplit(u).netloc.lower()
    if host(final_url) != host(long_url): return True
    head = body.lower()
    return 'preview' in head and ('tinyurl' in head or 'is.gd' in head)


def shorten(long_url: str, code: str, opener=urllib.request.urlopen) -> str:
    """A short, typable address for the join link, from a free shortener that needs no account. Returns '' when none answers.

    is.gd first, with a readable alias (thv plus the room code), then is.gd with its own alias, then TinyURL. The result is only used
    when it redirects to the join page and that page is not a preview or warning page, so a refused or broken short link never reaches the projector."""
    q = urllib.parse.quote(long_url, safe='')
    alias = 'thv' + ''.join(c for c in code.lower() if c.isalnum())
    tries = [f'https://is.gd/create.php?format=simple&url={q}&shorturl={alias}', f'https://is.gd/create.php?format=simple&url={q}',
             f'https://tinyurl.com/api-create.php?url={q}']
    for api in tries:
        try:
            with opener(api, timeout=8) as r: short = r.read().decode('utf-8', 'replace').strip()
        except Exception: continue
        if not re.fullmatch(r'https://(is\.gd|tinyurl\.com)/[A-Za-z0-9_-]{3,40}', short): continue
        try:
            with opener(short, timeout=10) as r:
                if r.status == 200 and f'room={code}' in r.geturl() and not interstitial(r.geturl(), r.read(4096).decode('utf-8', 'replace'), long_url): return short[len('https://'):]
        except Exception: continue
    return ''


def create_session(port: int, passcode: str, public: str = '') -> dict:
    req = urllib.request.Request(f'http://127.0.0.1:{port}/api/rooms', method='POST', headers={'Content-Type': 'application/json'},
                                 data=json.dumps({'title': TITLE, 'passcode': passcode, 'preset': PRESET}).encode())
    with urllib.request.urlopen(req, timeout=10) as r: session = json.load(r)
    if public.endswith('.trycloudflare.com'):
        short = shorten(f'{public}/?room={session["code"]}&edition=cambridge', session['code'])
        if short: session['short'] = short   # shown on the projector instead of the long tunnel address
    return session


def join_lines(public: str, session: dict) -> list:
    """What the black window says about the join link. With no short link, the long one is the only way in, and the instructor is told so plainly."""
    long_link = f'{public}/?room={session["code"]}&edition=cambridge'
    if session.get('short'): return [f'  Join link:   {session["short"]}', f'  Long join link: {long_link}']   # plan B if the short link fails at the venue (council loop 4)
    return ['  NO SHORT LINK: is.gd and TinyURL did not answer, so the room would have to type the long address.',
            f'  Long join link: {long_link}',
            '  The long link and the room code are also on the instructor console (Projector view). Close this window and double-click again to try for a short one.']


def key_action(line: str):
    """What a line typed in the black window does: 'new' starts a fresh session, an empty line or "console" opens the console again, anything else is ignored."""
    word = line.strip().lower()
    return 'new' if word == 'new' else 'console' if word in ('', 'console') else None


REOPEN_GAP = 5.0   # seconds: a second Enter inside this window is ignored, so a double press never opens two consoles


def reopen_ok(now: float, last: float, gap: float = REOPEN_GAP) -> bool:
    """True when enough time has passed since the console was last opened for another Enter to open it again."""
    return now - last >= gap


def console_link(public: str, session: dict) -> str:
    """The console reads the session from the #launch= part and removes it from the address bar."""
    blob = base64.urlsafe_b64encode(json.dumps(session).encode()).decode().rstrip('=')
    return f'{public}/classroom#launch={blob}'


def main() -> None:
    os.chdir(ROOT)
    disable_quick_edit()   # first, so a click in the black window during the 30 to 90 seconds before READY cannot pause the launcher
    if sys.version_info < (3, 10): raise SystemExit('This needs Python 3.10 or newer. Install it from https://www.python.org/downloads/ and double-click again.')
    passcode = secrets.token_urlsafe(9)   # made up at each launch, never written to the repository
    port = free_port()
    data_dir = fresh_data_dir()   # the answers database lives here, outside the game folder and any Dropbox sync, and is deleted when this window closes
    env = server_env(passcode, port, data_dir)
    procs = []
    try:
        say('Starting the game server on this laptop ...')
        procs.append(subprocess.Popen([sys.executable, '-m', 'server.app'], cwd=ROOT, env=env))
        if not get_ok(f'http://127.0.0.1:{port}/api/health', 30): raise SystemExit('The game server did not start.')
        exe = cloudflared()
        say('Opening the public link (Cloudflare, free, no account) ...')
        cf = subprocess.Popen([exe, 'tunnel', '--no-autoupdate', '--url', f'http://127.0.0.1:{port}'],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', bufsize=1)
        procs.append(cf)
        public = tunnel_url(iter(cf.stdout.readline, ''))
        say('Waiting until the public link answers ...')
        if not get_ok(public + '/api/health', 90): raise SystemExit('The public link did not answer. Close this window and double-click again.')
        session = create_session(port, passcode, public)
        open_console(console_link(public, session)); opened = time.time(); keep_awake(); disable_quick_edit()   # again: opening a browser can hand the console back its default mode
        say('')
        say(f'READY. Build {build_id()}. The instructor console is open in your browser. Click Projector view.')
        for line in join_lines(public, session): say(line)
        say(f'  Room code:   {session["code"]}')
        say('If you close the browser tab, click this window and press Enter once. The console opens again on the same session.')
        say('To start a fresh session instead, type new and press Enter.')
        say('Keep this window open during the class. Closing it ends the class link, and the room would have to join again.')
        def keys():
            nonlocal session, opened
            try:
                for line in sys.stdin:
                    what = key_action(line)
                    if what == 'new':
                        session = create_session(port, passcode, public); say(f'New session {session["code"]}.')
                        for ln in join_lines(public, session): say(ln)
                    elif what is None: continue   # a stray key and Enter does nothing
                    elif not reopen_ok(time.time(), opened): say('The console was opened a moment ago. Wait 5 seconds before pressing Enter again.'); continue   # one press opens it; a second press must not open another
                    open_console(console_link(public, session)); opened = time.time()
            except (OSError, ValueError): pass   # no keyboard (a test run): the console link is simply not offered again
        threading.Thread(target=keys, daemon=True).start()
        while all(p.poll() is None for p in procs): time.sleep(2)
        say('The server or the public link stopped. Close this window and double-click again. The room will need the new link.')
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            if p.poll() is None: p.terminate()
        for p in procs:
            try: p.wait(timeout=5)
            except Exception: pass
        shutil.rmtree(data_dir, ignore_errors=True)   # best effort: the server has stopped, so the database files can go


if __name__ == '__main__':
    main()
