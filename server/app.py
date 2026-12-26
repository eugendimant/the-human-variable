"""HTTP server for the game, the live classroom and the tutor. Standard library only.

Run locally:   python start_classroom.py            (binds 127.0.0.1:8502)
In a container: HOST=0.0.0.0 PORT=8080 python -m server.app
Environment: see docs/DEPLOYMENT.md.
"""
from __future__ import annotations
import hmac, json, os, re, sys, threading, time, urllib.parse
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .classroom import BANK, CHALLENGES, ClassroomError, Forbidden, Conflict, NotFound, Store, public_challenge, ROOT
from .tutor import PRESETS, Tutor, is_follow

DATA = Path(os.environ.get('THV_DATA_DIR', str(ROOT / 'server' / 'data')))
DATA.mkdir(parents=True, exist_ok=True)
STORE = Store(os.environ.get('THV_DB', str(DATA / 'classroom.sqlite3')))
TUTOR = Tutor(str(DATA / 'tutor_cache.sqlite3'))
PASSCODE = os.environ.get('THV_INSTRUCTOR_PASSCODE', '')
TRUST_PROXY = os.environ.get('THV_TRUST_PROXY', '') == '1'
FRAME_ANCESTORS = os.environ.get('THV_FRAME_ANCESTORS', "'self'")
STATIC = {'/': 'index.html', '/index.html': 'index.html', '/classroom': 'classroom.html', '/classroom.html': 'classroom.html'}
SHOW_DECK = os.environ.get('THV_SHOW_DECK', '')   # the slides for the one-window show: a file on this laptop, never part of the repository
LOOPBACK = os.environ.get('HOST', '127.0.0.1') in ('127.0.0.1', 'localhost', '::1')

DIMANT = re.compile('Dimant')
SOURCE_PRIVATE = ('takeaway', 'flags', 'title')   # many paper titles state their finding, so titles travel with the evidence
def public_source(s: dict) -> dict:
    """Bibliographic record only: takeaways and notes state findings, so they travel with the evidence."""
    out = {k: v for k, v in s.items() if k not in SOURCE_PRIVATE}
    if DIMANT.search(s.get('authors_full') or s.get('authors') or ''): out.pop('url', None); out.pop('doi', None)   # a paper's link and its listed title would join a decision to a finding-stating title; both arrive with the evidence (review 56, m-10)
    out['verification'] = {k: v for k, v in s.get('verification', {}).items() if k in ('status', 'checked', 'metadata', 'text_read')}
    return out
SRC_DECISIONS = {}
for _c in BANK['challenges']:
    for _s in _c['sources']: SRC_DECISIONS.setdefault(_s, []).append(_c['id'])
def with_sources(c: dict, hide=None) -> dict:
    """A full decision plus the private fields of its sources, for /api/reveal and /api/library.
    A source's takeaway can state a sibling decision's answer, so during a class it travels only once every decision on that source is open."""
    keys = lambda sid: ('flags',) if hide and any(hide(x) for x in SRC_DECISIONS.get(sid, []) if x in CHALLENGES) else ('takeaway', 'title', 'flags', 'url', 'doi')
    return c | {'sourceNotes': {sid: {k: BANK['sources'][sid][k] for k in keys(sid) if k in BANK['sources'][sid]} | (
        {'note': BANK['sources'][sid]['verification']['note']} if BANK['sources'][sid].get('verification', {}).get('note') else {}) for sid in c['sources'] if sid in BANK['sources']}}
def public_bank() -> dict:
    """The bank as served to browsers: questions and bibliographic records, no answers. Evidence is fetched after a call is locked."""
    return {k: v for k, v in BANK.items() if k not in ('challenges', 'retired', 'unused_sources', 'sources', 'themes')} | {
        'public': True, 'sources': {sid: public_source(s) for sid, s in BANK['sources'].items()},
        'bandPapers': sorted(({'title': s['title'], 'url': s['url'], 'year': s['year']} for s in BANK['sources'].values() if DIMANT.search(s.get('authors_full') or s.get('authors') or '') and s.get('title')), key=lambda r: (-r['year'], r['title'])),   # the landing page names the owner's papers on purpose (owner, 2026-11-12); a list with no source id, so a title cannot be read against its decision (review 56, m-10)
        'themes': [{k: t[k] for k in t if k != 'principle'} for t in BANK.get('themes', [])], 'challenges': [public_challenge(c) | {'sources': c['sources'], 'theme': c.get('theme')} for c in BANK['challenges'] if c['id'] in CHALLENGES]}

def _public_page(name: str) -> bytes:
    html = (ROOT / name).read_text(encoding='utf-8')
    data = json.dumps(public_bank(), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    out, n = re.subn(r'<script>const BANK = .*?;</script>', lambda m: '<script>const BANK = ' + data + ';</script>', html, count=1, flags=re.S)
    assert n == 1, name
    return out.encode('utf-8')
PAGES = {}
def page(name: str) -> bytes:
    f = ROOT / name; key = (name, f.stat().st_mtime)
    if key not in PAGES: PAGES.clear(); PAGES[key] = _public_page(name)
    return PAGES[key]

def blocked(cid: str) -> bool:
    """During a live class on this server, evidence is released only for decisions the class has already revealed."""
    locked, allowed = STORE.class_lock()
    # a decision open or closed-but-unrevealed in any class stays held even if the instructor's console went quiet
    held = STORE.open_challenges()
    # siblings on the same paper stay held too: a sibling's text can state the open decision's answer
    return (locked and cid not in allowed) or cid in held or any(set(CHALLENGES[cid]['sources']) & set(CHALLENGES[h]['sources']) for h in held if h in CHALLENGES and cid in CHALLENGES)
CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       f"font-src 'self' data:; connect-src 'self'{' https://*.trycloudflare.com https://ntfy.sh' if os.environ.get('THV_SPARE_LINKS') else ''}; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors {FRAME_ANCESTORS}")

# The public addresses of this class, kept by the launcher on the same laptop: a page that loses one address asks the next, and the projector shows the short link that works.
LINKS: dict = {'all': [], 'past': [], 'short': '', 'public': '', 'code': '', 'stuck': False, 'v': 0}
def set_links(d: dict) -> dict:
    ok = lambda u: isinstance(u, str) and re.fullmatch(r'https://[a-z0-9-]+\.trycloudflare\.com', u)
    LINKS.update({'all': [u for u in d.get('all') or [] if ok(u)][:4], 'past': [u for u in d.get('past') or [] if ok(u)][:20], 'public': d['public'] if ok(d.get('public')) else '', 'short': 'eugendimant.github.io/go' if d.get('short') == 'eugendimant.github.io/go' else '', 'code': d['code'] if re.fullmatch(r'[A-Z0-9]{4,8}', str(d.get('code', ''))) else '', 'stuck': d.get('stuck') is True, 'v': LINKS['v'] + 1})
    return {'v': LINKS['v']}

class Limiter:
    """Token bucket per (client ip, bucket name)."""
    # Per-client buckets (X-Client-Id, a random id each browser keeps) plus a generous per-IP ceiling,
    # because a whole class often shares one campus NAT address.
    RULES = {'read': (4.0, 20), 'write': (2.0, 12), 'create': (10 / 3600, 10), 'tutor': (0.5, 6),
             'ip_read': (150.0, 400), 'ip_admin_read': (20.0, 60), 'ip_write': (60.0, 200), 'join': (1.0, 130), 'ip_join': (5.0, 300), 'ip_tutor': (2.0, 30)}  # join burst covers a full class (120) behind one NAT
    def __init__(self): self.b = defaultdict(lambda: [0.0, 0.0]); self.lock = threading.Lock()
    def allow(self, ip: str, name: str) -> bool:
        rate, burst = self.RULES[name]; now = time.time()
        with self.lock:
            tokens, last = self.b[(ip, name)]
            tokens = burst if last == 0 else min(burst, tokens + (now - last) * rate)
            if tokens < 1: self.b[(ip, name)] = [tokens, now]; return False
            self.b[(ip, name)] = [tokens - 1, now]
            if len(self.b) > 50000:   # drop buckets idle for ten minutes (they would be full again anyway)
                for k in [k for k, v in self.b.items() if now - v[1] > 600]: del self.b[k]
            return True
LIMIT = Limiter()
CODE_RE = re.compile(r'^/api/rooms/([A-Z2-9]{4,8})(/[a-z.]+)?$')

SHOW_LOCK = threading.RLock()

def show_file() -> Path: return Path(STORE.path).with_name('show.json')

def kept_show() -> str:
    """Where the presenter's show stood, as text for its page. Lives beside the answers, so it goes when they go."""
    try:
        with SHOW_LOCK: d = json.loads(show_file().read_text(encoding='utf-8'))
        return json.dumps(d).replace('<', '\\u003c')
    except (OSError, ValueError): return '{}'

class Handler(BaseHTTPRequestHandler):
    server_version = 'THV'; sys_version = ''
    timeout = 15  # drop idle or slow connections (slowloris)
    def log_message(self, fmt, *args):
        if os.environ.get('THV_ACCESS_LOG') == '1': super().log_message(fmt, *args)

    def ip(self) -> str:
        # Behind one trusted proxy, the right-most X-Forwarded-For entry is the one the proxy saw; earlier entries are client-supplied.
        if TRUST_PROXY and self.headers.get('X-Forwarded-For'): return self.headers['X-Forwarded-For'].split(',')[-1].strip()
        return self.client_address[0]

    def headers_common(self):
        self.send_header('X-Content-Type-Options', 'nosniff'); self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', CSP); self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
        self.send_header('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')

    def json(self, status: int, data, extra: dict | None = None):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type', 'application/json; charset=utf-8'); self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store'); self.headers_common()
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.cross(); self.end_headers(); self.wfile.write(body)

    def cross(self):
        """A page opened at one public address of this class, also one that has stopped since, may ask the class at the other one. No cookies are used, so nothing is shared beyond what the page sends itself."""
        o = self.headers.get('Origin', '')
        if (o in LINKS['all'] or o in LINKS.get('past', ())) and CODE_RE.match(urllib.parse.urlsplit(self.path).path): self.send_header('Access-Control-Allow-Origin', o); self.send_header('Vary', 'Origin')

    def do_OPTIONS(self):
        self.send_response(204); self.send_header('Content-Length', '0'); self.headers_common(); self.cross()
        self.send_header('Access-Control-Allow-Methods', 'GET, POST'); self.send_header('Access-Control-Allow-Headers', 'content-type, x-client-id, x-room-token'); self.send_header('Access-Control-Max-Age', '600'); self.end_headers()

    def body(self) -> dict:
        n = int(self.headers.get('Content-Length') or 0)
        if n < 0 or n > 8192: raise ClassroomError('Request too large')
        if n and 'application/json' not in (self.headers.get('Content-Type') or ''): raise ClassroomError('Send JSON')
        try: raw = self.rfile.read(n)
        except (TimeoutError, OSError): raise ClassroomError('The request body arrived too slowly')   # review 30, m16: a slow body was a 500
        if len(raw) < n: raise ClassroomError('The request body was cut off')
        try: d = json.loads(raw or b'{}')
        except ValueError: raise ClassroomError('Send valid JSON')
        if not isinstance(d, dict): raise ClassroomError('Send a JSON object')
        return d

    def key(self) -> str: return self.headers.get('X-Instructor-Key', '')

    def client(self) -> str: return re.sub(r'[^A-Za-z0-9_-]', '', self.headers.get('X-Client-Id', ''))[:40]

    def valid_admin(self) -> bool:
        """The key must open the room in the path; a forged header falls through to the shared buckets (audit 43)."""
        m = CODE_RE.match(urllib.parse.urlsplit(self.path).path)
        if not m: return False
        try: return STORE.is_admin(m.group(1), self.key())
        except Exception: return False

    def allowed(self, kind: str) -> bool:
        ip = self.ip()
        if kind == 'read' and self.key() and self.valid_admin(): return LIMIT.allow(ip + '|admin', 'ip_admin_read')   # the instructor's console polls on its own per-address bucket, never squeezed by 120 phones (review 32, m17); a forged header earns at most this small bucket
        if not LIMIT.allow(ip, 'ip_' + kind): return False
        return LIMIT.allow(ip + '|' + self.client(), kind)

    def do_HEAD(self):
        """For uptime monitors: status and headers only."""
        p = urllib.parse.urlsplit(self.path).path
        ok = p in STATIC or p == '/api/health'
        self.send_response(200 if ok else 404)
        self.send_header('Content-Type', 'text/html; charset=utf-8' if p in STATIC else 'application/json')
        self.send_header('Content-Length', '0'); self.headers_common(); self.end_headers()

    def on_this_laptop(self) -> bool:
        """The show and its slides open only in a browser on the presenter's own laptop. Whatever comes through the public link carries that link's host name and Cloudflare's headers."""
        host = (self.headers.get('Host') or '').rsplit(':', 1)[0]
        return LOOPBACK and host in ('127.0.0.1', 'localhost') and self.client_address[0] in ('127.0.0.1', '::1') and not any(k.lower().startswith(('cf-', 'x-forwarded')) for k in self.headers.keys())

    def html(self, data: bytes):
        self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-cache'); self.headers_common(); self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path); p = u.path; qs = urllib.parse.parse_qs(u.query)
        try:
            if p == '/' and LINKS.get('code') and 'room' not in qs and not self.on_this_laptop():   # the bare address of the public link is the way into the class
                self.send_response(302); self.send_header('Location', f"/?room={LINKS['code']}&edition=cambridge"); self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', '0'); self.headers_common(); self.end_headers(); return
            if p in STATIC:
                data = page(STATIC[p])
                self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'no-cache'); self.headers_common(); self.end_headers(); self.wfile.write(data); return
            if p in ('/show', '/show/deck', '/show/desk'):
                if not self.on_this_laptop() or not SHOW_DECK or not Path(SHOW_DECK).is_file(): return self.json(404, {'error': 'Not found'})
                if p == '/show/deck': return self.html(Path(SHOW_DECK).read_bytes())
                if p == '/show/desk': return self.html((ROOT / 'src' / 'desk.html').read_bytes())
                return self.html((ROOT / 'src' / 'show.html').read_text(encoding='utf-8').replace('/*@SHOW_JS@*/', (ROOT / 'src' / 'show.js').read_text(encoding='utf-8').replace('/*@KEPT@*/{}', kept_show())).encode('utf-8'))
            if not self.allowed('read'): return self.json(429, {'error': 'Too many requests. Wait a moment.'}, {'Retry-After': '2'})
            if p == '/api/health': return self.json(200, {'ok': True, 'decisions': len(CHALLENGES), 'tutor': TUTOR.enabled, 'class_lock': STORE.class_lock()[0]})
            if p == '/api/tutor/status': return self.json(200, TUTOR.status((qs.get('client') or [''])[0][:40]))
            if p == '/api/challenges': return self.json(200, {'challenges': [public_challenge(c) for c in CHALLENGES.values()]})
            if p.startswith('/api/reveal/'):
                cid = urllib.parse.unquote(p.rsplit('/', 1)[1])
                if cid not in CHALLENGES: return self.json(404, {'error': 'Unknown decision'})
                if blocked(cid): return self.json(409, {'error': 'A live class is running on this server. Practice mode returns when it ends, and revealed decisions stay open.', 'class_lock': True})
                return self.json(200, with_sources(CHALLENGES[cid], blocked))
            if p == '/api/library':
                locked = STORE.class_lock()[0]
                return self.json(200, {'challenges': [with_sources(c, blocked) for c in CHALLENGES.values() if not blocked(c['id'])], 'class_lock': locked,
                                       'themes': [] if locked else BANK.get('themes', [])})
            if p == '/api/instructor/bank':
                code = (qs.get('code') or [''])[0].upper()
                if not STORE.is_admin(code, self.key()): return self.json(403, {'error': 'Instructor key required'})
                return self.json(200, {'challenges': list(CHALLENGES.values())})
            m = CODE_RE.match(p)
            if m:
                code, sub = m.group(1), m.group(2)
                if sub is None:
                    admin = bool(self.key()) and STORE.is_admin(code, self.key())
                    s = STORE.state(code, admin=admin)
                    tag = f"{s['version']}:{s['responses']}:{s['participants']}" + (f":{LINKS['v']}" if LINKS['v'] else '')
                    if (qs.get('v') or [''])[0] == tag: return self.json(200, {'same': True})
                    s['etag'] = tag
                    if LINKS['all']: s['links'] = LINKS['all']
                    if admin and LINKS['public']: s['public'], s['short'] = LINKS['public'], LINKS['short']
                    if admin and LINKS.get('stuck'): s['stuck'] = True
                    if s.get('challenge'):
                        s['decision'] = public_challenge(CHALLENGES[s['challenge']])
                        if s['phase'] == 'revealed': s['evidence'] = CHALLENGES[s['challenge']]
                    s['admin'] = admin
                    tok = self.headers.get('X-Room-Token', '')
                    if not admin and tok and s.get('challenge') and s['phase'] in ('open', 'closed', 'revealed'):   # a reloaded laptop learns the answer the room already holds (council loop 6, M-5)
                        try: s['my_answer'] = {'answer': STORE.my_answer(code, tok, s['challenge'])}
                        except ClassroomError: pass
                        try:
                            if CHALLENGES[s['challenge']].get('own'): s['my_answer']['note'] = STORE.my_note(code, tok, s['challenge'])
                            if CHALLENGES[s['challenge']].get('mirror'): s['my_answer']['guess'] = STORE.my_guess(code, tok, s['challenge'])
                        except ClassroomError: pass
                    if not admin and tok and (s['phase'] == 'results' or (s['phase'] == 'revealed' and CHALLENGES[s['challenge']].get('own'))):   # a participant's own record at the results, computed on the server from the same raw totals as the projector's top three
                        try: s['mine'] = STORE.mine(code, tok)
                        except ClassroomError: pass
                    return self.json(200, s)
                if sub == '/export.csv':
                    data = STORE.export_csv(code, self.key()).encode('utf-8-sig')
                    self.send_response(200); self.send_header('Content-Type', 'text/csv; charset=utf-8'); self.send_header('Content-Disposition', f'attachment; filename="human-variable-{code}.csv"')
                    self.send_header('Content-Length', str(len(data))); self.send_header('Cache-Control', 'no-store'); self.headers_common(); self.end_headers(); self.wfile.write(data); return
                if sub == '/report':
                    return self.json(200, {'html': STORE.report(code, self.key())})   # as data: the launcher writes it to a file on the presenter's laptop
            self.json(404, {'error': 'Not found'})
        except ClassroomError as e: self.json(e.status, {'error': str(e)})
        except Exception: self.json(500, {'error': 'Server error'})

    def do_POST(self):
        p = urllib.parse.urlsplit(self.path).path
        try:
            d = self.body()
            if p == '/api/tutor':
                who = self.client() or re.sub(r'[^A-Za-z0-9_-]', '', str(d.get('client', '')))[:40]   # header or body: one bucket per browser, not per network
                if not LIMIT.allow(self.ip() + '|' + who, 'tutor'): return self.json(429, {'error': 'Ask again in a few seconds.'}, {'Retry-After': '3'})
                if not isinstance(d.get('question', ''), str) or not isinstance(d.get('challenge'), (str, type(None))): return self.json(400, {'error': 'Send the question and the decision id as text.'})   # review 29, m14: a JSON object here returned 500
                q = str(d.get('question', ''))
                cheap = not TUTOR.enabled or q.strip() in PRESETS.values() or is_follow(q, d.get('challenge'))  # curated answers cost nothing upstream
                if not cheap and not LIMIT.allow(self.ip(), 'ip_tutor'): return self.json(429, {'error': 'The tutor is busy on this network. Ask again in a moment.'}, {'Retry-After': '5'})
                cid = d.get('challenge')
                if cid and blocked(cid): return self.json(200, {'answer': 'The tutor opens for this decision after your instructor reveals it.', 'citations': [], 'mode': 'locked'})
                return self.json(200, TUTOR.ask(q, cid, str(d.get('client', ''))[:40] or self.ip(), ip=self.ip(), exclude=blocked if (STORE.class_lock()[0] or STORE.open_challenges()) else None))
            if p == '/show/at':
                if not self.on_this_laptop() or not SHOW_DECK: return self.json(404, {'error': 'Not found'})
                f = show_file(); new = f.with_suffix('.tmp')
                with SHOW_LOCK:
                    old = json.loads(kept_show())
                    if old.get('code') != d.get('code') or (old.get('t') or 0) <= (d.get('t') or 0): new.write_text(json.dumps(d), encoding='utf-8'); os.replace(new, f)   # whole or not at all, and never an older place over a newer one
                return self.json(200, {'ok': True})
            if p == '/api/links':
                if not self.on_this_laptop() or not PASSCODE or not hmac.compare_digest(str(d.get('passcode', '')).encode(), PASSCODE.encode()): return self.json(404, {'error': 'Not found'})
                return self.json(200, set_links(d))
            if p == '/api/rooms':
                if not LIMIT.allow(self.ip(), 'create'): return self.json(429, {'error': 'Too many sessions created from this network. Try again later.'})
                if not PASSCODE and not LOOPBACK: return self.json(403, {'error': 'This server has no instructor passcode set. Set THV_INSTRUCTOR_PASSCODE before creating sessions.'})
                if PASSCODE and not hmac.compare_digest(str(d.get('passcode', '')).encode(), PASSCODE.encode()): return self.json(403, {'error': 'Instructor passcode required'})
                return self.json(201, STORE.create(d.get('title', ''), d.get('preset', '')))
            m = CODE_RE.match(p)
            instructor = bool(m and m.group(2) == '/control' and self.key() and STORE.is_admin(m.group(1), self.key()))
            if m and m.group(2) == '/join':   # joins have their own bucket only, so a class joining behind one NAT does not use up the answer budget (review 28)
                if not LIMIT.allow(self.ip(), 'ip_join') or not LIMIT.allow(self.ip() + '|join|' + m.group(1), 'join'): return self.json(429, {'error': 'Too many joins from this network. Wait a moment.'}, {'Retry-After': '5'})
                return self.json(200, STORE.join(m.group(1), d.get('name', '')))
            if instructor:   # the instructor's controls have their own bucket, so students on the same campus NAT cannot throttle them
                if not LIMIT.allow(self.ip() + '|instructor', 'write'): return self.json(429, {'error': 'Too many requests. Wait a moment.'}, {'Retry-After': '2'})
            elif not self.allowed('write'): return self.json(429, {'error': 'Too many requests. Wait a moment.'}, {'Retry-After': '2'})
            if m:
                code, sub = m.group(1), m.group(2)
                if sub == '/responses': return self.json(200, STORE.submit(code, d.get('token', ''), d.get('answer'), d.get('confidence'), d.get('challenge'), d.get('note', '')))
                if sub == '/name': return self.json(200, STORE.set_name(code, d.get('token', ''), d.get('name')))
                if sub == '/control': return self.json(200, STORE.control(code, self.key(), str(d.get('action', '')), d.get('challenge')))
            self.json(404, {'error': 'Not found'})
        except ClassroomError as e: self.json(e.status, {'error': str(e)})
        except (ValueError, json.JSONDecodeError): self.json(400, {'error': 'Malformed request'})
        except Exception: self.json(500, {'error': 'Server error'})

class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128
    def handle_error(self, request, client_address):   # a laptop that closes its tab in the middle of an answer is no news for the presenter's window
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)): super().handle_error(request, client_address)

def _housekeeping():
    while True:
        time.sleep(600)
        try: STORE.purge(); TUTOR.purge_cache()
        except Exception: pass

def serve(host: str | None = None, port: int | None = None):
    host = host or os.environ.get('HOST', '127.0.0.1'); port = port or int(os.environ.get('PORT', '8502'))
    httpd = Server((host, port), Handler)
    STORE.purge(); TUTOR.purge_cache(); threading.Thread(target=_housekeeping, daemon=True).start()
    if not os.environ.get('THV_QUIET'): print(f'The Human Variable on http://{"localhost" if host in ("127.0.0.1", "0.0.0.0") else host}:{port}/   classroom: /classroom   tutor: {"Gemini" if TUTOR.enabled else "curated only"}', flush=True)
    httpd.serve_forever()

if __name__ == '__main__':
    serve()
