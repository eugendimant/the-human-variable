"""One-click start for the Cambridge live class (Windows: double-click start_cambridge.bat).

Starts the server on this laptop with a passcode made up at launch, opens a free Cloudflare
quick tunnel (no account), creates the class session and opens the instructor console at the
public address, so the join link, QR code and room code on screen work from any laptop.
Close this window to stop everything.
"""
from __future__ import annotations
import base64, json, os, platform, re, secrets, shutil, socket, subprocess, sys, threading, time, urllib.request, webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRESET = 'cambridge-emba-2027'
TITLE = 'Cambridge Judge EMBA'
BIN = ROOT / '.cloudflared'
RELEASE = 'https://github.com/cloudflare/cloudflared/releases/latest/download/'
URL_RE = re.compile(r'https://[a-z0-9-]+\.trycloudflare\.com')


def say(msg: str) -> None:
    print(msg, flush=True)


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
    say('Downloading cloudflared once (about 40 MB) from github.com/cloudflare ...')
    tmp = BIN / (name + '.part')
    urllib.request.urlretrieve(RELEASE + name, tmp)
    if name.endswith('.tgz'):
        import tarfile
        with tarfile.open(tmp) as t: t.extract('cloudflared', BIN, filter='data')
        tmp.unlink()
    else:
        tmp.replace(exe)
    if os.name != 'nt': exe.chmod(0o755)
    return str(exe)


def tunnel_url(lines, timeout: float = 90) -> str:
    """The https://....trycloudflare.com address cloudflared prints while it starts."""
    end, seen = time.time() + timeout, []
    for line in lines:
        m = URL_RE.search(line)
        if m and m.group(0) != 'https://api.trycloudflare.com': return m.group(0)
        seen.append(line.rstrip())
        if time.time() > end: break
    raise SystemExit('Cloudflare did not give a public link. Check the internet connection and double-click again.\n' + '\n'.join(seen[-5:]))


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
    with urllib.request.urlopen(req, timeout=10) as r: return json.load(r)


def console_link(public: str, session: dict) -> str:
    """The console reads the session from the #launch= part and removes it from the address bar."""
    blob = base64.urlsafe_b64encode(json.dumps(session).encode()).decode().rstrip('=')
    return f'{public}/classroom#launch={blob}'


def main() -> None:
    os.chdir(ROOT)
    passcode = secrets.token_urlsafe(9)   # made up at each launch, never written to the repository
    port = free_port()
    env = dict(os.environ, HOST='127.0.0.1', PORT=str(port), THV_INSTRUCTOR_PASSCODE=passcode)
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
        threading.Thread(target=lambda: [None for _ in iter(cf.stdout.readline, '')], daemon=True).start()   # keep reading so cloudflared never blocks
        say('Waiting until the public link answers ...')
        if not get_ok(public + '/api/health', 90): raise SystemExit('The public link did not answer. Close this window and double-click again.')
        session = create_session(port, passcode)
        webbrowser.open(console_link(public, session))
        say('')
        say('READY. The instructor console is open in your browser. Click Projector view.')
        say(f'  Join link:   {public}/?room={session["code"]}&edition=cambridge')
        say(f'  Room code:   {session["code"]}')
        say(f'  Passcode for a new session, if you need one: {passcode}')
        say('Keep this window open during the class. Close it to stop.')
        while all(p.poll() is None for p in procs): time.sleep(2)
        say('The server or the public link stopped. Close this window and double-click again.')
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            if p.poll() is None: p.terminate()


if __name__ == '__main__':
    main()
