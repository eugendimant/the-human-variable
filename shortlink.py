"""One short address for every class: eugendimant.github.io/go plus the five-letter code on the screen.

The page there (launcher/go.html is its source) is the same every time. Only today's address of the class changes, so the launcher leaves it, sealed
with keys made from the class code, on ntfy.sh, a free message board that needs no account and forgets a message after twelve hours. A laptop with the
code finds the message, opens it and goes to the class. Without the code nobody can read it or put another one in its place."""
from __future__ import annotations
import base64, hashlib, hmac, json, re, secrets, time, urllib.request

SHORT = 'eugendimant.github.io/go'
BOARD = 'https://ntfy.sh/'
TWO = 'name="thv-way" content="in-order"'   # stands in a page that tries the addresses one after the other. An older page takes whichever answers first, so it gets only one
MARK = 'thv-go-1'   # stands in the page and in the keys: a page of another generation is not used
HOST_RE = re.compile(r'[a-z0-9-]+\.trycloudflare\.com')


def keys(code: str) -> tuple:
    """The name of the message and the two keys that seal it, all from the class code."""
    k = hashlib.pbkdf2_hmac('sha256', code.upper().encode(), MARK.encode(), 100_000, 96)
    return 'thv' + k[:16].hex(), k[32:64], k[64:]


def _mix(key: bytes, nonce: bytes, data: bytes) -> bytes:
    pad = b''.join(hmac.new(key, nonce + bytes([i]), 'sha256').digest() for i in range(len(data) // 32 + 1))
    return bytes(a ^ b for a, b in zip(data, pad))


def seal(code: str, hosts: list) -> str:
    _, enc, mac = keys(code); nonce = secrets.token_bytes(16); body = nonce + _mix(enc, nonce, ' '.join(hosts).encode())
    return base64.urlsafe_b64encode(hmac.new(mac, body, 'sha256').digest()[:16] + body).decode().rstrip('=')


def unseal(code: str, text: str) -> list:
    """The addresses in a sealed message, or an empty list when it was not made with this code."""
    _, enc, mac = keys(code)
    try: raw = base64.urlsafe_b64decode(text + '=' * (-len(text) % 4))
    except ValueError: return []
    if len(raw) < 33 or not hmac.compare_digest(raw[:16], hmac.new(mac, raw[16:], 'sha256').digest()[:16]): return []
    return [h for h in _mix(enc, raw[16:32], raw[32:]).decode('utf-8', 'replace').split(' ') if HOST_RE.fullmatch(h)]


def look(code: str, opener=urllib.request.urlopen) -> list:
    """What a laptop that types the code would find now."""
    with opener(f'{BOARD}{keys(code)[0]}/json?poll=1&since=12h', timeout=8) as r: lines = r.read().decode('utf-8', 'replace').splitlines()
    for ln in reversed(lines):
        try: m = json.loads(ln)
        except ValueError: continue
        got = unseal(code, str(m.get('message', ''))) if isinstance(m, dict) else []
        if got: return got
    return []


def publish(code: str, links: list, opener=urllib.request.urlopen, pause: float = 1.0) -> str:
    """Leave the addresses under the code, then check the whole way as a student's laptop would go it. Returns the short address, or '' when a step fails,
    so an address that does not work never reaches the projector."""
    hosts = [u.removeprefix('https://') for u in links if HOST_RE.fullmatch(u.removeprefix('https://'))]
    if not hosts: return ''
    try:
        with opener(f'https://{SHORT}/', timeout=8) as r: page = r.read().decode('utf-8', 'replace') if r.status == 200 else ''
        if MARK not in page: return ''
        if TWO not in page: hosts = hosts[:1]
        with opener(urllib.request.Request(BOARD + keys(code)[0], data=seal(code, hosts).encode(), method='POST', headers={'Firebase': 'no'}), timeout=8) as r: r.read()
        for _ in range(8):   # the board needs a moment before it hands a new message out
            if look(code, opener) == hosts: break
            time.sleep(pause)
        else: return ''
        return SHORT
    except (OSError, ValueError): return ''
