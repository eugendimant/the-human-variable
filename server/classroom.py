"""Live classroom sessions: instructor-controlled rounds, anonymous participants, aggregate reveals.

Storage is SQLite in WAL mode (one file, safe for one server process with many threads).
State that every participant polls is cached in memory and versioned, so 50 phones polling
every two seconds cost a dictionary lookup, not a database query.
"""
from __future__ import annotations
import csv, hashlib, hmac, html, io, json, math, os, random, re, secrets, sqlite3, statistics, threading, time, unicodedata
from pathlib import Path
from . import scoring

ROOT = Path(__file__).resolve().parents[1]
BANK = json.loads((ROOT / 'src' / 'bank.json').read_text(encoding='utf-8'))
LIVE_SOURCES = {k for k, s in BANK['sources'].items() if s.get('verification', {}).get('status') != 'quarantined'}
CHALLENGES = {c['id']: c for c in BANK['challenges'] if all(s in LIVE_SOURCES for s in c['sources'])}
# Session sequences: an ordered list of decisions an instructor loads in the console (bank key `presets`).
# They live beside the curated paths, not among them, so the home page, path counts and path gates are unchanged.
PRESETS = {p['id']: p | {'ids': [i for i in p['ids'] if i in CHALLENGES]} for p in BANK.get('presets', [])}
NAME_MAX = 24   # a full name fits on the projected results (loop 13: 16 cut "Alexandria Konst")

SURE = 80   # from this certainty on, an answer to a claim counts as given by somebody who felt sure
NOTE_MAX = 40   # the few words in which a participant names a fix of their own

def clean_name(raw, limit: int = NAME_MAX) -> str:
    """A display name for the room's results: untrusted text, so no control, format (bidi) or private-use characters,
    at most one combining mark per letter, single spaces, and at most `limit` characters of whole words followed by an ellipsis. Escaped again wherever it is shown."""
    if not isinstance(raw, str): return ''
    out, prev_mark = [], False
    for ch in unicodedata.normalize('NFC', raw[:200]):
        cat = unicodedata.category(ch)
        if cat[0] == 'C': ch, cat = ' ', 'Zs'   # Cc, Cf (bidi overrides, zero-width), Co, Cs, Cn
        if cat[0] == 'Z': ch = ' '
        if cat == 'Mn':
            if prev_mark: continue
            prev_mark = True
        else: prev_mark = False
        out.append(ch)
    s = re.sub(r'\s+', ' ', ''.join(out)).strip()
    if len(s) <= limit: return s
    # never cut inside a word: whole words that fit, then an ellipsis (one long word is cut at the limit and marked the same way)
    k = s.rfind(' ', 0, limit + 1)
    return (s[:k] if k >= 1 else s[:limit]).rstrip(' -\u2010\u2011\'\u2019.,') + '\u2026'   # no dangling hyphen, apostrophe or space before the ellipsis (loop 15)

RETENTION_HOURS = float(os.environ.get('THV_RETENTION_HOURS', '48'))
MAX_PARTICIPANTS = int(os.environ.get('THV_MAX_PARTICIPANTS', '120'))
CLASS_LOCK_HOURS = float(os.environ.get('THV_CLASS_LOCK_HOURS', '3'))
# A class holds the lock only while its instructor is active: the open console refreshes it, students joining do not.
OPEN_HOLD_HOURS = float(os.environ.get('THV_OPEN_HOLD_HOURS', '2'))   # an abandoned room releases its open decision after two quiet hours, not six (review 53, m-6)
CLASS_LOCK_IDLE_MIN = float(os.environ.get('THV_CLASS_LOCK_IDLE_MIN', '20'))  # measured from instructor activity only
CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'  # no 0/O/1/I

class ClassroomError(Exception):
    status = 400
class NotFound(ClassroomError):
    status = 404
class Forbidden(ClassroomError):
    status = 403
class Conflict(ClassroomError):
    status = 409

def _h(token: str) -> str: return hashlib.sha256(token.encode()).hexdigest()

def answer_text(c, a):
    """Readable answer for the CSV export."""
    f, o = c.get('format'), c.get('options') or []
    try:
        if f in ('choice', 'causal', 'poll'): return o[a]
        if f == 'multi': return ' + '.join(o[i] for i in a)
        if f == 'rank': return ' > '.join(o[i] for i in a)
        if f == 'allocate': return '; '.join(f'{o[i]}: {v}' for i, v in enumerate(a))
        if f == 'delegate':
            ch = c['delegate']['choices']; return '; '.join(f"{t['text']}: {ch[v]}" for t, v in zip(c['delegate']['tasks'], a))
        if f == 'forecast': return f'{a}% true'
        if f == 'estimate': return f"{a}{c['estimate'].get('unit', '%')}"
    except (IndexError, KeyError, TypeError): pass
    return ''

def half_up(x: float) -> int:
    """Round half up (32.5 is 33), never Python's banker's rounding: the phone and the projector show one integer (council loop 4)."""
    return int(math.floor(x + 0.5 + 1e-9))

def _q(t: str) -> str:
    """An option set off in quotation marks inside a sentence, single marks outside when the option already holds a quotation (loop 8)."""
    t = t.rstrip('. ')
    return f'\u2018{t}\u2019' if '\u201c' in t else f'\u201c{t}\u201d'

def _num(v, unit='%') -> str: return f"{v:g}".replace('-', '\u2212') + unit

def popular(c: dict, answers: list, joined: int | None = None) -> dict:
    """The room's most common answer to one decision, and, when more than half the room gave the same answer and the
    evidence says otherwise, a consensus miss written as text parts (plain, bold) for the results screen."""
    f, o, n = c['format'], c.get('options') or [], len(answers)
    out = {'evidence': c.get('answerTitle', ''), 'popular': None, 'miss': None, 'gap': None}
    if not n: return out
    room = 'this room' if joined is None or n >= joined else f'the {n} who answered'   # a majority of respondents is not a majority of the room when some skipped
    def tally(keys):
        counts = {}
        for k in keys:
            if k is not None: counts[k] = counts.get(k, 0) + 1
        if not counts: return None, 0
        k = max(counts, key=lambda x: (counts[x], -list(counts).index(x)))
        return k, counts[k]
    pct = lambda k: half_up(100 * k / n)
    def wrong_most(g, m, right_n):
        """The most common answer is wrong (it beats the right answer outright): a gap, and a miss when more than half the room gave it."""
        if m <= right_n: return
        out['gap'] = g
        if 2 * m > n: out['miss'] = g
    if f in ('choice', 'causal', 'multi'):
        key = (lambda a: a) if f != 'multi' else (lambda a: tuple(sorted(a)))
        k, m = tally(key(a) for a in answers)
        text = o[k] if f != 'multi' else ' + '.join(o[i] for i in k)
        right = (k == c['answer']) if f != 'multi' else set(k) == set(c['multiAnswers'])
        out['popular'] = {'label': 'Most chose', 'text': text, 'pct': pct(m)}
        bold = lambda idx: [x for j, i in enumerate(idx) for x in ([[0, ' and ']] if j else []) + [[1, _q(o[i])]]]   # each option on its own, joined in plain words
        if not right: wrong_most({'pct': pct(m), 'parts': [[0, f'{pct(m)}% of {room} chose ']] + bold(k if f == 'multi' else [k]) + [[0, '. The study found ']] + bold(sorted(c['multiAnswers']) if f == 'multi' else [c['answer']]) + [[0, '.']]}, m, sum(1 for a in answers if key(a) == (c['answer'] if f != 'multi' else tuple(sorted(c['multiAnswers'])))))
    elif f == 'forecast':
        k, m = tally(('true' if a > 50 else 'false' if a < 50 else None) for a in answers)
        if k:
            truth = 'true' if c['forecast']['truth'] else 'false'
            out['popular'] = {'label': 'Most said', 'text': k, 'pct': pct(m)}
            if k != truth: wrong_most({'pct': pct(m), 'parts': [[0, f'{pct(m)}% of {room} said the claim was '], [1, k], [0, '. The study found it '], [1, truth], [0, '.']]}, m, sum(1 for a in answers if (a > 50) == (truth == 'true') and a != 50))
    elif f == 'estimate':
        e = c['estimate']; u = e.get('unit', '%'); lo, hi = e['target'] - e['tolerance'], e['target'] + e['tolerance']
        out['popular'] = {'label': 'Middle guess', 'text': _num(int(statistics.median(answers) + .5) if all(float(x).is_integer() and x >= 0 for x in answers) else statistics.median(answers), u), 'pct': None}
        gap = _num(e['tolerance'], '') + (' percentage points' if u == '%' else ' ' + u.strip() if u.strip() else '')
        k, m = tally(f'more than {gap} below' if a < lo else f'more than {gap} above' if a > hi else None for a in answers)
        if k: wrong_most({'pct': pct(m), 'parts': [[0, f'{pct(m)}% of {room} estimated '], [1, k], [0, ' the study’s '], [1, _num(e['target'], u)], [0, '.']]}, m, sum(1 for a in answers if lo <= a <= hi))   # says how far off, not a band edge (round 2 review, m10)
    elif f == 'rank':
        top = next((g for g in (c.get('rankTies') or []) if c['rankAnswer'][0] in g), [c['rankAnswer'][0]])
        start = rank_start(c)
        k, m = tally(a[0] for a in answers if a and not rank_is_lazy(a, start))   # only orders somebody really changed count as a pick: not the start order, and not one adjacent swap of it, which is the least the lock demands (loop 9)
        if k is not None:
            out['popular'] = {'label': 'Most put first', 'text': o[k], 'pct': pct(m)}
            if k not in top and k != rank_start(c)[0]: wrong_most({'pct': pct(m), 'parts': [[0, f'{pct(m)}% of {room} put '], [1, _q(o[k])], [0, ' first. The study ranked '], [1, ' or '.join(_q(o[i]) for i in top)], [0, ' first.']]}, m, sum(1 for a in answers if a and a[0] in top))
    elif f == 'allocate':
        v = c['allocate']['values']; best = c['allocate'].get('best') or [v.index(max(v))]
        k, m = tally((a.index(max(a)) if a.count(max(a)) == 1 else None) for a in answers)
        if k is not None:
            out['popular'] = {'label': 'Most put the most points on', 'text': o[k], 'pct': pct(m)}
            if k not in best: wrong_most({'pct': pct(m), 'parts': [[0, f'{pct(m)}% of {room} put the most points on '], [1, _q(o[k])], [0, '. The study found '], [1, ' or '.join(_q(o[i]) for i in best)], [0, ' worked best.']]}, m, sum(1 for a in answers if a.count(max(a)) == 1 and a.index(max(a)) in best))
    return out

class Store:
    def __init__(self, path: str | Path):
        self.path = str(path); self._local = threading.local(); self.lock = threading.Lock()
        self.cache: dict[str, dict] = {}; self._beats: dict[str, float] = {}
        db = self.db()
        db.executescript('''
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS sessions(code TEXT PRIMARY KEY, secret_hash TEXT NOT NULL, title TEXT, challenge TEXT, phase TEXT NOT NULL DEFAULT 'lobby', version INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL, touched REAL NOT NULL, played TEXT NOT NULL DEFAULT '[]');
        CREATE TABLE IF NOT EXISTS participants(code TEXT, token_hash TEXT, num INTEGER, joined REAL, PRIMARY KEY(code, token_hash));
        CREATE TABLE IF NOT EXISTS responses(code TEXT, num INTEGER, challenge TEXT, answer TEXT, confidence INTEGER, score REAL, correct INTEGER, created REAL, PRIMARY KEY(code, num, challenge));
        CREATE TABLE IF NOT EXISTS notes(code TEXT, num INTEGER, challenge TEXT, note TEXT, PRIMARY KEY(code, num, challenge));
        CREATE INDEX IF NOT EXISTS r_cc ON responses(code, challenge);
        ''')
        cols = {r[1] for r in db.execute('PRAGMA table_info(sessions)')}
        if 'revealed' not in cols: db.execute("ALTER TABLE sessions ADD COLUMN revealed TEXT NOT NULL DEFAULT '[]'")
        if 'joining' not in cols: db.execute("ALTER TABLE sessions ADD COLUMN joining INTEGER NOT NULL DEFAULT 1")
        if 'beat' not in cols: db.execute("ALTER TABLE sessions ADD COLUMN beat REAL NOT NULL DEFAULT 0")  # last instructor activity
        if 'preset' not in cols: db.execute("ALTER TABLE sessions ADD COLUMN preset TEXT NOT NULL DEFAULT ''")   # the loaded session sequence, if any
        if 'name' not in {r[1] for r in db.execute('PRAGMA table_info(participants)')}: db.execute("ALTER TABLE participants ADD COLUMN name TEXT NOT NULL DEFAULT ''")   # optional display name, deleted with the session
        db.commit()

    def db(self) -> sqlite3.Connection:
        c = getattr(self._local, 'c', None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=15, check_same_thread=False)
            c.execute('PRAGMA busy_timeout=15000'); c.execute('PRAGMA synchronous=NORMAL')
            self._local.c = c
        return c

    # ---- instructor ----
    def create(self, title: str = '', preset: str = '') -> dict:
        self.purge()
        title = str(title or '')[:80]
        preset = preset if isinstance(preset, str) and preset in PRESETS else ''
        secret = secrets.token_urlsafe(24); now = time.time()
        with self.lock:
            db = self.db()
            for _ in range(20):
                code = ''.join(secrets.choice(CODE_ALPHABET) for _ in range(5))
                try:
                    db.execute('INSERT INTO sessions(code, secret_hash, title, created, touched, beat, preset) VALUES(?,?,?,?,?,?,?)', (code, _h(secret), title, now, now, now, preset)); db.commit()
                    self.cache.pop(code, None)
                    return {'code': code, 'secret': secret, 'title': title, 'preset': preset}
                except sqlite3.IntegrityError:
                    continue
        raise ClassroomError('Could not allocate a session code')

    def _row(self, code: str):
        r = self.db().execute('SELECT code, secret_hash, title, challenge, phase, version, created, played FROM sessions WHERE code=?', (code,)).fetchone()
        if not r: raise NotFound('No session with that code. Check the code on the instructor screen.')
        return r

    def is_admin(self, code: str, secret: str) -> bool:
        r = self._row(code); return bool(secret) and hmac.compare_digest(r[1], _h(secret))

    def require_admin(self, code: str, secret: str):
        if not self.is_admin(code, secret): raise Forbidden('Instructor key required')

    def control(self, code: str, secret: str, action: str, challenge: str | None = None) -> dict:
        self.require_admin(code, secret)
        r = self._row(code); phase = r[4]; played = json.loads(r[7])
        if action == 'open':
            if not isinstance(challenge, str) or challenge not in CHALLENGES: raise ClassroomError('Unknown decision')   # a malformed id is a 400, not a 500 (review 37, m10)
            if challenge not in played: played.append(challenge)
            rev = [x for x in json.loads(self.db().execute('SELECT revealed FROM sessions WHERE code=?', (code,)).fetchone()[0]) if x != challenge]
            sql, args = 'UPDATE sessions SET challenge=?, phase=?, played=?, revealed=?', [challenge, 'open', json.dumps(played), json.dumps(rev)]
        elif action == 'close':
            if phase != 'open': raise Conflict('Nothing is open')
            sql, args = 'UPDATE sessions SET phase=?', ['closed']
        elif action == 'reveal':
            if phase not in ('open', 'closed'): raise Conflict('Open a decision first')
            rev = json.loads(self.db().execute('SELECT revealed FROM sessions WHERE code=?', (code,)).fetchone()[0])
            if r[3] not in rev: rev.append(r[3])
            sql, args = 'UPDATE sessions SET phase=?, revealed=?', ['revealed', json.dumps(rev)]
        elif action in ('lockjoin', 'unlockjoin'):
            sql, args = 'UPDATE sessions SET joining=?', [0 if action == 'lockjoin' else 1]
        elif action == 'lobby':
            sql, args = 'UPDATE sessions SET phase=?', ['lobby']
        elif action == 'preset':   # load a session sequence, or clear it with an empty id
            if challenge not in ('', None) and (not isinstance(challenge, str) or challenge not in PRESETS): raise ClassroomError('Unknown sequence')
            sql, args = 'UPDATE sessions SET preset=?', [challenge or '']
        elif action == 'results':   # the room's results across every revealed decision, for the projector
            if phase in ('open', 'closed'): raise Conflict('Reveal the open decision first')
            if not json.loads(self.db().execute('SELECT revealed FROM sessions WHERE code=?', (code,)).fetchone()[0]): raise Conflict('Reveal at least one decision first')
            sql, args = 'UPDATE sessions SET phase=?', ['results']
        elif action == 'end':
            self.delete(code, secret); return {'ended': True}
        else:
            raise ClassroomError('Unknown action')
        with self.lock:
            db = self.db(); db.execute(sql + ', version=version+1, touched=?, beat=? WHERE code=?', (*args, time.time(), time.time(), code)); db.commit()
            self.cache.pop(code, None); self._open = None; self._lock = None
        return self.state(code, admin=True)

    def delete(self, code: str, secret: str):
        self.require_admin(code, secret)
        with self.lock:
            db = self.db()
            for t in ('responses', 'notes', 'participants', 'sessions'): db.execute(f'DELETE FROM {t} WHERE code=?', (code,))
            db.commit(); self.cache.pop(code, None)

    # ---- participants ----
    def join(self, code: str, name='') -> dict:
        code = str(code or '').strip().upper()[:8]; name = clean_name(name)
        self._row(code)
        with self.lock:
            db = self.db()
            n = db.execute('SELECT COUNT(*) FROM participants WHERE code=?', (code,)).fetchone()[0]
            if n >= MAX_PARTICIPANTS: raise Conflict('This session is full')
            if not db.execute('SELECT joining FROM sessions WHERE code=?', (code,)).fetchone()[0]: raise Conflict('The instructor has closed joining for this session.')
            token = secrets.token_urlsafe(18)
            db.execute('INSERT INTO participants(code, token_hash, num, joined, name) VALUES(?,?,?,?,?)', (code, _h(token), n + 1, time.time(), name))
            db.execute('UPDATE sessions SET touched=? WHERE code=?', (time.time(), code)); db.commit()
            self.cache.pop(code, None)
            edition = PRESETS.get(db.execute('SELECT preset FROM sessions WHERE code=?', (code,)).fetchone()[0] or '', {}).get('edition', '')
        return {'code': code, 'token': token, 'number': n + 1, 'name': name, 'edition': edition}

    def set_name(self, code: str, token: str, name) -> dict:
        """A participant sets or clears the name shown on the room's results."""
        self._row(code); self._participant(code, token)
        if not isinstance(name, str): raise ClassroomError('Send the name as text')
        name = clean_name(name)
        with self.lock:
            db = self.db(); db.execute('UPDATE participants SET name=? WHERE code=? AND token_hash=?', (name, code, _h(str(token or '')))); db.commit()
            self.cache.pop(code, None)
        return {'name': name}

    def _participant(self, code: str, token: str) -> int:
        r = self.db().execute('SELECT num FROM participants WHERE code=? AND token_hash=?', (code, _h(str(token or '')))).fetchone()
        if not r: raise Forbidden('Join the session first')
        return r[0]

    def submit(self, code: str, token: str, answer, confidence=None, challenge=None, note='') -> dict:
        r = self._row(code); num = self._participant(code, token)
        if r[4] != 'open': raise Conflict('Responses are closed for this decision')
        if challenge is not None and challenge != r[3]: raise Conflict('The class has moved on. That answer was for an earlier decision')   # never filed under another decision (audit 49, M1)
        c = CHALLENGES[r[3]]
        if not scoring.valid(c, answer): raise ClassroomError('That answer does not fit this decision')
        if confidence is not None and (type(confidence) not in (int, float) or not 0 <= confidence <= 100): raise ClassroomError('Confidence must be 0 to 100')
        if c.get('mirror'):   # the question about the room takes two answers: the person's own, and a guess at the share of the room
            if confidence is None: raise ClassroomError('Add your guess about the room')
            confidence = half_up(confidence)
        else: confidence = None   # no other format asks for a second figure; a client that still sends one is not stored (owner, 2026-11-19)
        s = scoring.score(c, answer)
        with self.lock:
            db = self.db()
            cur = db.execute('INSERT OR IGNORE INTO responses VALUES(?,?,?,?,?,?,?,?)', (code, num, c['id'], json.dumps(answer), confidence, s['score'], int(s['correct']), time.time()))
            note = clean_name(note, NOTE_MAX) if c.get('own') else ''   # only the closing question takes words
            if note and cur.rowcount == 1: db.execute('INSERT OR REPLACE INTO notes VALUES(?,?,?,?)', (code, num, c['id'], note))
            db.execute('UPDATE sessions SET touched=? WHERE code=?', (time.time(), code))
            db.commit(); accepted = cur.rowcount == 1
            if accepted: self.cache.pop(code, None)
        if accepted: return {'accepted': True, 'message': 'Recorded', 'answer': answer}
        return {'accepted': False, 'message': 'You already answered this decision', 'answer': self.my_answer(code, token, c['id'])}   # the stored answer comes back, so a second lock never shows a different answer from the one the room scored (council loop 6, M-5)

    def my_answer(self, code: str, token: str, cid: str):
        """This participant's own stored answer to a decision, or None: a reloaded laptop shows the answer the room holds."""
        num = self._participant(code, token)
        r = self.db().execute('SELECT answer FROM responses WHERE code=? AND num=? AND challenge=?', (code, num, cid)).fetchone()
        return json.loads(r[0]) if r else None

    def my_guess(self, code: str, token: str, cid: str):
        r = self.db().execute('SELECT confidence FROM responses WHERE code=? AND num=? AND challenge=?', (code, self._participant(code, token), cid)).fetchone()
        return r[0] if r else None

    def my_note(self, code: str, token: str, cid: str) -> str:
        r = self.db().execute('SELECT note FROM notes WHERE code=? AND num=? AND challenge=?', (code, self._participant(code, token), cid)).fetchone()
        return r[0] if r else ''

    # ---- reads ----
    def heartbeat(self, code: str):
        """The instructor console is open: keep the class alive (at most one write a minute)."""
        now = time.time(); last = self._beats.get(code, 0)
        if now - last < 60: return
        self._beats[code] = now
        with self.lock:
            db = self.db(); db.execute('UPDATE sessions SET touched=?, beat=? WHERE code=?', (now, now, code)); db.commit()

    def state(self, code: str, admin: bool = False) -> dict:
        code = str(code or '').upper()
        if admin: self.heartbeat(code)
        hit = self.cache.get(code)
        if hit is None or time.time() - hit['_t'] > 30:
            r = self._row(code); db = self.db()
            n_part = db.execute('SELECT COUNT(*) FROM participants WHERE code=?', (code,)).fetchone()[0]
            n_resp = db.execute('SELECT COUNT(*) FROM responses WHERE code=? AND challenge=?', (code, r[3])).fetchone()[0] if r[3] else 0
            joining, preset, revealed = db.execute('SELECT joining, preset, revealed FROM sessions WHERE code=?', (code,)).fetchone()
            hit = {'_t': time.time(), 'code': r[0], 'title': r[2], 'challenge': r[3], 'phase': r[4], 'version': r[5], 'participants': n_part, 'responses': n_resp, 'joining': bool(joining), '_revealed': json.loads(revealed), '_played': json.loads(r[7])}
            if preset in PRESETS: hit.update({'preset': preset, 'sequence': PRESETS[preset]['ids'], 'edition': PRESETS[preset].get('edition', '')})
            if r[4] == 'revealed' and r[3]: hit['aggregate'] = self.aggregate(code, r[3])
            if r[3] and r[4] in ('open', 'closed', 'revealed'): hit['_voices'] = self.voices(code, r[3], r[4])
            if r[4] == 'results': hit['_scoreboard'] = self.scoreboard(code)
            self.cache[code] = hit
        out = {k: v for k, v in hit.items() if not k.startswith('_')}
        if not admin and out['phase'] != 'revealed': out.pop('aggregate', None)
        if admin: out['revealed'] = hit['_revealed']; out['played'] = hit['_played']   # the console's sequence counts what is done
        if admin and '_voices' in hit: out['voices'] = hit['_voices']   # whom the presenter can call on: never sent to a participant
        if admin and '_scoreboard' in hit: out['scoreboard'] = hit['_scoreboard']   # names and totals go to the console (and its projector view) only
        return out

    def voices(self, code: str, cid: str, phase: str) -> list:
        """People the presenter can call on, for the presenter's own screens. The closing question: everyone's pick with the words they gave their fix, as the answers come in.
        A scored decision, once revealed: those who gave a name and were right, best first."""
        c = CHALLENGES[cid]; own = bool(c.get('own'))
        if not own and (phase != 'revealed' or c['format'] == 'poll'): return []
        rows = self.db().execute('SELECT r.num, p.name, r.answer, r.score, r.correct, n.note FROM responses r JOIN participants p ON p.code = r.code AND p.num = r.num LEFT JOIN notes n ON n.code = r.code AND n.num = r.num AND n.challenge = r.challenge WHERE r.code=? AND r.challenge=? ORDER BY r.score DESC, r.created', (code, cid)).fetchall()
        if own: return [{'number': k, 'name': n or '', 'answer': json.loads(a), 'note': t or ''} for k, n, a, _, _, t in rows]
        return [{'number': k, 'name': n} for k, n, _, _, ok, _ in rows if ok and n]

    def _tally(self, code: str):
        """The revealed, scored decisions of a session, their stored responses, the names and each participant's totals: one place, so the room's top three and a participant's own average come from the same raw numbers."""
        db = self.db()
        every = [x for x in json.loads(db.execute('SELECT revealed FROM sessions WHERE code=?', (code,)).fetchone()[0]) if x in CHALLENGES]
        revealed = [x for x in every if CHALLENGES[x]['format'] != 'poll']   # a class poll has no answer key: never in the room's score, top three or misses
        names = dict(db.execute('SELECT num, name FROM participants WHERE code=?', (code,)).fetchall())
        rows = [(num, cid, json.loads(a), sc, ok) for num, cid, a, sc, ok in db.execute('SELECT num, challenge, answer, score, correct FROM responses WHERE code=?', (code,)).fetchall() if cid in revealed]
        people = {}
        for num, cid, a, sc, ok in rows:
            p = people.setdefault(num, {'number': num, 'name': names.get(num, ''), 'total': 0.0, 'answered': 0, 'matched': 0})
            p['total'] += sc; p['answered'] += 1; p['matched'] += ok
        return every, revealed, names, rows, people

    @staticmethod
    def _average(p: dict) -> int:
        return half_up(100 * p['total'] / p['answered'])   # computed once from the raw total, rounded half up

    def mine(self, code: str, token: str) -> dict | None:
        """One participant's own record over the revealed decisions, for their phone at the results: the same integer the projector shows."""
        num = self._participant(code, token)
        tally = self._tally(code); p = tally[4].get(num)
        if not p: return None
        right = {cid: [sum(r[4] for r in tally[3] if r[1] == cid), sum(1 for r in tally[3] if r[1] == cid)] for cid in tally[1]}   # for the page to keep: how many of the room had each finding right
        out = {'average': self._average(p), 'answered': p['answered'], 'matched': p['matched'], 'room': half_up(100 * sum(r[3] for r in tally[3]) / len(tally[3])), 'right': right}
        fc = [(r[2], CHALLENGES[r[1]]['forecast']['truth']) for r in tally[3] if r[0] == num and CHALLENGES[r[1]]['format'] == 'forecast' and max(r[2], 100 - r[2]) >= SURE]
        out['sure'] = [len(fc), sum(1 for a, t in fc if bool(t) == (a > 50)), SURE]   # how often this person felt sure, and how often that was right
        for cid in tally[0]:
            m = self.aggregate(code, cid).get('mirror') if CHALLENGES[cid].get('mirror') else None
            if m: out['mirror'] = {'id': cid, 'yes': m['yes'], 'guess': self.my_guess(code, token, cid)}
        return out

    def scoreboard(self, code: str) -> dict:
        """The room against the evidence, over every decision this session has revealed, from the stored responses.
        A participant who skipped decisions is scored over the decisions they answered, ranked below everyone who answered more, and the count is reported."""
        every, revealed, names, rows, people = self._tally(code)
        decisions, all_scores = [], [sc for _, _, _, sc, _ in rows]
        for cid in revealed:
            c = CHALLENGES[cid]; rs = [r for r in rows if r[1] == cid]; n = len(rs)
            d = {'id': cid, 'title': c['title'], 'format': c['format'], 'n': n,
                 'share': half_up(100 * sum(r[4] for r in rs) / n) if n else None,
                 'meanScore': half_up(100 * sum(r[3] for r in rs) / n) if n else None}
            d.update(popular(c, [r[2] for r in rs], len(names)))
            decisions.append(d)
        # most decisions answered first, then the average per answered decision: skipping a risky forecast can never lift anyone up the list
        ranked = sorted(people.values(), key=lambda p: (-p['answered'], -p['total'] / p['answered'], p['number']))
        top = [p | {'total': half_up(100 * p['total']), 'average': self._average(p)} for p in ranked[:3]]
        answered = [d for d in decisions if d['n']]
        worst = min(answered, key=lambda d: (d['share'], revealed.index(d['id']))) if answered else None
        misses = sorted([d for d in answered if d.get('miss')], key=lambda d: -d['miss']['pct'])
        gaps = sorted([d for d in answered if d.get('gap')], key=lambda d: (-d['gap']['pct'], revealed.index(d['id'])))   # the most common wrong answer, whether or not it was a majority
        shift = None   # the before-and-after poll, once revealed: how many of those who answered both changed their answer (no fixed number is ever written)
        for cid in every:
            if CHALLENGES[cid]['format'] == 'poll' and CHALLENGES[cid].get('compare') in CHALLENGES:
                cmp = self.aggregate(code, cid).get('compare')
                if cmp and cmp['both']: shift = {'both': cmp['both'], 'moved': cmp['moved']} | ({'towards': cmp['towards']} if 'towards' in cmp else {})
        fc = [(a, CHALLENGES[cid]['forecast']['truth']) for _, cid, a, _, _ in rows if CHALLENGES[cid]['format'] == 'forecast']
        sure = [bool(truth) == (a > 50) for a, truth in fc if max(a, 100 - a) >= SURE]   # how often people were right when they felt sure
        return {'sure': {'n': len(sure), 'right': sum(sure), 'from': SURE}, 'answerers': len(people), 'meanMatched': sum(p['matched'] for p in people.values()) / len(people) if people else None, 'shift': shift, 'decisions': decisions, 'n_decisions': len(revealed), 'participants': len(people),
                'meanScore': half_up(100 * sum(all_scores) / len(all_scores)) if all_scores else None,
                'top': top, 'misses': [d['id'] for d in misses], 'gaps': [d['id'] for d in gaps], 'biggestMiss': worst['id'] if worst else None}

    def aggregate(self, code: str, cid: str) -> dict:
        c = CHALLENGES[cid]; f = c['format']
        rows = self.db().execute('SELECT answer, confidence, score, correct FROM responses WHERE code=? AND challenge=?', (code, cid)).fetchall()
        ans = [json.loads(a) for a, *_ in rows]; n = len(rows)
        scored = f != 'poll'
        out = {'n': n, 'format': f, 'meanScore': half_up(100 * sum(r[2] for r in rows) / n) if n and scored else None,
               'shareCorrect': half_up(100 * sum(r[3] for r in rows) / n) if n and scored else None,
               'meanConfidence': None if c.get('mirror') else half_up(statistics.mean([r[1] for r in rows if r[1] is not None])) if any(r[1] is not None for r in rows) else None}
        if f in ('choice', 'causal', 'multi', 'poll'):
            counts = [0] * len(c['options'])
            for a in ans:
                for i in (a if isinstance(a, list) else [a]): counts[i] += 1
            out['counts'] = counts
        if f == 'poll' and c.get('compare') in CHALLENGES and len(CHALLENGES[c['compare']]['options']) == len(c['options']):
            # the same question asked earlier: the earlier split, and how many of those who answered both changed their answer
            db = self.db(); q = 'SELECT num, answer FROM responses WHERE code=? AND challenge=?'
            before = {num: json.loads(a) for num, a in db.execute(q, (code, c['compare'])).fetchall()}
            after = {num: json.loads(a) for num, a in db.execute(q, (code, cid)).fetchall()}
            prior = [0] * len(c['options'])
            for a in before.values():
                if type(a) is int and 0 <= a < len(prior): prior[a] += 1
            both = [k for k in after if k in before]
            # one pair of counts over the same people: those who answered both times, so before and after share one total
            pb, pa = [0] * len(c['options']), [0] * len(c['options'])
            for k in both:
                if type(before[k]) is int and 0 <= before[k] < len(pb): pb[before[k]] += 1
                if type(after[k]) is int and 0 <= after[k] < len(pa): pa[after[k]] += 1
            out['compare'] = {'id': c['compare'], 'n': len(before), 'counts': prior, 'both': len(both), 'moved': sum(1 for k in both if before[k] != after[k]), 'bothBefore': pb, 'bothAfter': pa}
            t = c.get('messageTowards')   # the one option the message names (an editorial field): a direction exists only when the bank states it
            if type(t) is int and 0 <= t < len(c['options']): out['compare']['towards'] = sum(1 for k in both if before[k] != t and after[k] == t); out['compare']['target'] = c['options'][t]   # named on the reveal, so a direction points at an answer (loop 8)
        if c.get('mirror') and n:   # what the room thinks, and what it guessed that it thinks
            g = [r[1] for r in rows if r[1] is not None]; pts = {}
            for x in g: pts[x] = pts.get(x, 0) + 1
            out['mirror'] = {'yes': half_up(100 * out['counts'][0] / n), 'points': sorted([v, k] for v, k in pts.items()), 'median': statistics.median(g) if g else None}
        if f in ('estimate', 'forecast'):
            lo, hi = (c['estimate']['min'], c['estimate']['max']) if f == 'estimate' else (0, 100)
            bins = 10; w = (hi - lo) / bins; hist = [0] * bins
            for a in ans: hist[min(bins - 1, int((a - lo) / w))] += 1
            pts = {}
            for a in ans: pts[a] = pts.get(a, 0) + 1
            out.update({'points': sorted([v, k] for v, k in pts.items()), 'hist': hist, 'lo': lo, 'hi': hi, 'median': statistics.median(ans) if ans else None, 'mean': round(statistics.mean(ans), 1) if ans else None})
        elif f == 'rank':
            k = len(c['options']); pos = [0.0] * k
            st0 = rank_start(c)   # the average counts every answer, so it matches the header; the lazy ones are counted apart and said so on the reveal (loop 10)
            for a in ans:
                for p, item in enumerate(a): pos[item] += p + 1
            out['meanPosition'] = [round(p / len(ans), 2) if ans else None for p in pos]
            if not c.get('rankTies'):   # how many answers had none, some or all of the pairs in the study's order: the projector's picture of the room, which names no item (loop 16)
                np = k * (k - 1) // 2; pairs = [0] * (np + 1)
                for r in rows: pairs[max(0, min(np, round(r[2] * np)))] += 1
                out['pairs'] = pairs
            out['nMoved'] = sum(1 for a in ans if not rank_is_lazy(a, st0))
        elif f == 'allocate':
            k = len(c['options']); out['meanShare'] = [round(sum(a[i] for a in ans) / n, 1) if n else None for i in range(k)]
        elif f == 'delegate':
            out['taskCounts'] = [[sum(1 for a in ans if a[t] == m) for m in range(len(c['delegate']['choices']))] for t in range(len(c['delegate']['tasks']))]
        return out

    def class_lock(self) -> tuple[bool, set]:
        """While any class with participants has been active in the last CLASS_LOCK_HOURS, evidence is released
        only for decisions that class has already revealed. Returns (locked, allowed ids). Cached for 2 s."""
        now = time.time(); hit = getattr(self, '_lock', None)
        if hit and now - hit[0] < 2: return hit[1]
        since = now - min(CLASS_LOCK_HOURS * 3600, CLASS_LOCK_IDLE_MIN * 60)
        rows = self.db().execute("SELECT s.revealed FROM sessions s WHERE s.beat > ? AND s.phase != 'ended' AND (s.phase IN ('open', 'closed') OR EXISTS (SELECT 1 FROM participants p WHERE p.code = s.code))", (since,)).fetchall()
        # With several classes, a decision is released only once every running class has revealed it.
        sets = [set(json.loads(rv)) for (rv,) in rows]
        allowed = set.intersection(*sets) if sets else set()
        val = (bool(rows), allowed); self._lock = (now, val); return val

    def open_challenges(self) -> set:
        """Decisions currently open or closed-but-unrevealed in a session whose console was active in the last OPEN_HOLD_HOURS (2) hours (cached for 2 s).
        Settled (tests/test_http.py): an open question stays held while the console is quiet, since an instructor may talk for longer than the lock's idle window."""
        now = time.time(); hit = getattr(self, '_open', None)
        if hit and now - hit[0] < 2: return hit[1]
        rows = self.db().execute("SELECT challenge FROM sessions WHERE phase IN ('open','closed') AND beat > ?", (now - OPEN_HOLD_HOURS * 3600,)).fetchall()   # instructor activity only, as for the lock
        val = {r[0] for r in rows if r[0]}; self._open = (now, val); return val

    # score: 0 to 100 for most formats; forecasts and point splits run from -100 (confident miss, or all points on a wrong option) to 100.
    def export_csv(self, code: str, secret: str) -> str:
        self.require_admin(code, secret)
        rows = self.db().execute('SELECT num, challenge, answer, confidence, score, correct, created FROM responses WHERE code=? ORDER BY challenge, num', (code,)).fetchall()
        buf = io.StringIO(); w = csv.writer(buf)
        w.writerow(['participant', 'decision_id', 'decision_title', 'format', 'answer', 'answer_text', 'confidence', 'score', 'correct', 'utc_time', 'note'])
        notes = {(k, i): t for k, i, t in self.db().execute('SELECT num, challenge, note FROM notes WHERE code=?', (code,))}
        safe = lambda x: x if re.fullmatch(r'-?\d+(\.\d+)?\s?%?[A-Za-z$]*', x) else "'" + x if x[:1] in '=+-@\t\r' else x   # a plain negative number is not a formula
        for num, cid, a, conf, sc, ok, t in rows:
            c = CHALLENGES.get(cid, {})
            w.writerow([f'P{num:03d}', cid, safe(str(c.get('title', ''))), c.get('format', ''), a, safe(answer_text(c, json.loads(a))), '' if conf is None else conf, half_up(100 * sc), ok, time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t)), safe(notes.get((num, cid), ''))])
        return buf.getvalue()

    def report(self, code: str, secret: str) -> str:
        """One page for the presenter to keep once the answers are gone: the room on each decision, its two polls, its view of itself, and the fixes it named. Totals and words only, never who wrote them."""
        self.require_admin(code, secret); e = html.escape; db = self.db(); r = self._row(code)
        every, revealed, names, rows, people = self._tally(code); sb = self.scoreboard(code)
        if not every: return ''
        part = lambda h, body: f'<h2>{e(h)}</h2>{body}' if body else ''
        line = lambda a, b, s='': f'<li><b>{e(a)}</b><span>{e(b)}{f"<small>{e(s)}</small>" if s else ""}</span></li>'
        done = [d for d in sb['decisions'] if d['n']]
        said = lambda d: f"{d['popular']['label']}: {d['popular']['text']}" + (f" ({d['popular']['pct']}%)" if d['popular']['pct'] is not None else '') + '.' if d.get('popular') else ''
        dec = ''.join(line(d['title'], f"{sum(x[4] for x in rows if x[1] == d['id'])} of {d['n']} right", ' '.join(t for t in (said(d), CHALLENGES[d['id']].get('answerTitle', '').rstrip('.') + '.') if t)) for d in done)
        s = sb['sure']; sure = f"<p>When people were at least {s['from']}% sure, they were right in {s['right']} of {s['n']} answers.</p>" if s['n'] else ''
        polls = ''
        for cid in every:
            c = CHALLENGES[cid]
            if c['format'] != 'poll' or c.get('own'): continue
            a = self.aggregate(code, cid); m = a.get('mirror')
            polls += line(c['question'], f"{m['yes']}% said yes. The middle guess was {half_up(m['median'])}%." if m and m['median'] is not None else ', '.join(f'{o}: {k}' for o, k in zip(c['options'], a['counts'])) + '.', f"{a['compare']['moved']} of {a['compare']['both']} changed their answer after the message." if a.get('compare') and a['compare']['both'] else '')
        fixes = ''
        for cid in every:
            c = CHALLENGES[cid]
            if not c.get('own'): continue
            said_ = [(json.loads(a), t or '') for a, t in db.execute('SELECT r.answer, n.note FROM responses r LEFT JOIN notes n ON n.code = r.code AND n.num = r.num AND n.challenge = r.challenge WHERE r.code=? AND r.challenge=? ORDER BY r.created', (code, cid)).fetchall()]
            fixes = ''.join(line(o, f'{sum(1 for a, _ in said_ if a == i)} chose it', '; '.join(t for a, t in said_ if a == i and t)) for i, o in enumerate(c['options']))
        day = time.strftime('%d %B %Y, %H:%M', time.localtime(r[6])).lstrip('0')
        avg = f"<p>On average, people got {sb['meanMatched']:.1f} of {sb['n_decisions']} right.</p>" if sb['meanMatched'] is not None else ''
        return ('<!doctype html><html lang="en-GB"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>The class of ' + e(day) + '</title>'
                '<style>body{margin:0 auto;padding:40px 24px;max-width:900px;font:16px/1.45 Arial,sans-serif;color:#111}h1{font-size:28px;margin:0}h2{font-size:19px;margin:28px 0 8px}ul{list-style:none;margin:0;padding:0;border-bottom:1px solid #ccc}li{display:grid;grid-template-columns:2fr 3fr;gap:18px;border-top:1px solid #ccc;padding:9px 0;break-inside:avoid}small{display:block;color:#555;font-size:14px}</style>'
                f'<h1>{e(r[2] or "The class")}</h1><p>{e(day)}. {len(names)} people joined.</p>' + part('The decisions', f'{avg}{sure}<ul>{dec}</ul>' if dec else '') + part('The room about itself', f'<ul>{polls}</ul>' if polls else '') + part('The fixes they named', f'<ul>{fixes}</ul>' if fixes else '') + '</html>')

    def purge(self):
        cutoff = time.time() - RETENTION_HOURS * 3600
        with self.lock:
            db = self.db(); old = [r[0] for r in db.execute('SELECT code FROM sessions WHERE touched < ?', (cutoff,))]
            for code in old:
                for t in ('responses', 'notes', 'participants', 'sessions'): db.execute(f'DELETE FROM {t} WHERE code=?', (code,))
                self.cache.pop(code, None)
            db.commit()
        return len(old)

def public_challenge(c: dict) -> dict:
    """Everything a participant needs to answer, nothing that reveals the answer."""
    keep = ('id', 'track', 'title', 'scene', 'question', 'options', 'format', 'rankLabel', 'dag', 'case', 'study', 'classOnly', 'compare', 'message', 'own', 'mirror')  # concept can name the result
    out = {k: c[k] for k in keep if k in c}
    if c['format'] == 'estimate':
        out['estimate'] = {k: c['estimate'][k] for k in ('min', 'max', 'label', 'unit', 'step', 'tolerance') if k in c['estimate']}
        n = str((c.get('study') or {}).get('n', ''))
        if any(abs(float(m) - c['estimate']['target']) <= c['estimate']['tolerance'] for m in re.findall(r'-?\d+(?:\.\d+)?', n.replace(',', ''))):
            out['study'] = {k: v for k, v in c['study'].items() if k != 'n'}   # a sample whose numbers sit in the scoring band stays off the wire, as off the screen (review 30)
    if c['format'] == 'forecast': out['forecast'] = {'claim': c['forecast']['claim']}
    if c['format'] == 'allocate': out['allocate'] = {k: c['allocate'][k] for k in ('total', 'step', 'label', 'prefix', 'suffix') if k in c['allocate']}  # allow-list: nothing that names the best arm
    if c['format'] == 'delegate': out['delegate'] = {'choices': c['delegate']['choices'], 'tasks': [{'text': t['text']} for t in c['delegate']['tasks']]}
    if 'dag' in c:  # the written explanation and the masked label state the answer; edge styles mark the questioned link
        d = c['dag']; out['dag'] = {k: v for k, v in d.items() if k not in ('alt', 'nodes', 'edges')}
        ren = {n['id']: f'n{i}' for i, n in enumerate(d['nodes'])}   # neutral ids: a masked node's id must not name it
        out['dag']['nodes'] = [{k: v for k, v in n.items() if k not in ('label', 'id')} | {'id': ren[n['id']], 'label': '?' if n.get('mask') else n['label']} for n in d['nodes']]
        out['dag']['edges'] = []   # links narrow the options; they arrive with the evidence
    if c['format'] == 'multi': out['pick'] = len(c['multiAnswers'])
    if c['format'] == 'rank': out['nRank'] = len(c['rankAnswer']); out['rankStart'] = rank_start(c)
    return out

def rank_is_lazy(a, start) -> bool:
    """True for the opening order and for any order one adjacent swap away from it. The lock needs one move, so a room of
    people who press one arrow each would otherwise look like a consensus (loop 9)."""
    if not isinstance(a, list) or len(a) != len(start): return False
    if a == start: return True
    diff = [i for i in range(len(a)) if a[i] != start[i]]
    return len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == start[diff[1]] and a[diff[1]] == start[diff[0]]

def rank_start(c: dict) -> list:
    """The order a ranking opens on, on every phone and on the projector list: fixed per decision and never the study's order,
    so locking without touching anything cannot score full marks and the projected list never shows the answer.
    It is also never the exact reverse of the study (a list in rising or falling order of the measured value is a hint)
    and never one adjacent swap away from the study's order (the one move the lock demands could not score full marks).
    Every phone opens on this order, so a room that keeps its first item, or swaps one neighbouring pair, has not made a pick:
    popular() never reports that as the room's consensus miss (loop 9)."""
    n = len(c['rankAnswer'])
    def swaps(o):
        for i in range(len(o) - 1):
            x = list(o); x[i], x[i + 1] = x[i + 1], x[i]; yield x
    def plain(o): return scoring.score(c, o)['score'] < 1
    def strict(o): return 0 < scoring.score(c, o)['score'] < 1 and all(plain(x) for x in swaps(o))
    for ok in (strict, plain):
        r = random.Random('rank-start:' + c['id'])
        for _ in range(200):
            o = list(range(n)); r.shuffle(o)
            if ok(o): return o
    return list(reversed(c['rankAnswer']))
