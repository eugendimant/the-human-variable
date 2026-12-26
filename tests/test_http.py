"""End-to-end over real HTTP: static pages, headers, a full classroom round, a 50-client load run, abuse limits."""
import concurrent.futures, json, threading, time, urllib.request, urllib.error
import pytest
from server import app, classroom as cl

@pytest.fixture(scope='module')
def base(tmp_path_factory):
    app.STORE = cl.Store(tmp_path_factory.mktemp('db') / 'h.sqlite3')
    srv = app.Server(('127.0.0.1', 0), app.Handler); t = threading.Thread(target=srv.serve_forever, daemon=True); t.start()
    yield f'http://127.0.0.1:{srv.server_address[1]}'
    srv.shutdown()

def req(base, path, data=None, key=None, client='c1', method=None, raw=False):
    h = {'X-Client-Id': client}
    if data is not None: h['Content-Type'] = 'application/json'
    if key: h['X-Instructor-Key'] = key
    r = urllib.request.Request(base + path, data=None if data is None else json.dumps(data).encode(), headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp: body = resp.read(); return resp.status, (body if raw else json.loads(body)), resp.headers
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}'), e.headers

def test_static_and_headers(base):
    for p in ('/', '/classroom'):
        s, body, h = req(base, p, raw=True)
        assert s == 200 and b'<!doctype html>' in body.lower()[:40]
        assert "frame-ancestors" in h['Content-Security-Policy'] and h['X-Content-Type-Options'] == 'nosniff'
    assert req(base, '/api/health')[1]['ok']
    assert req(base, '/../server/app.py')[0] == 404

def test_full_round(base):
    s, room, _ = req(base, '/api/rooms', {'title': 'Exec Ed'}); assert s == 201
    code, key = room['code'], room['secret']
    st, state, _ = req(base, f'/api/rooms/{code}'); assert state['phase'] == 'lobby' and not state['admin']
    assert req(base, f'/api/rooms/{code}', key=key)[1]['admin']
    c = next(x for x in cl.CHALLENGES.values() if x['format'] == 'choice')
    assert req(base, f'/api/rooms/{code}/control', {'action': 'open', 'challenge': c['id']}, key='bad')[0] == 403
    assert req(base, f'/api/rooms/{code}/control', {'action': 'open', 'challenge': c['id']}, key=key)[0] == 200
    toks = [req(base, f'/api/rooms/{code}/join', {}, client=f'p{i}')[1]['token'] for i in range(5)]
    for i, t in enumerate(toks): assert req(base, f'/api/rooms/{code}/responses', {'token': t, 'answer': i % len(c['options']), 'confidence': 70}, client=f'p{i}')[1]['accepted']
    st = req(base, f'/api/rooms/{code}')[1]; assert st['responses'] == 5 and 'aggregate' not in st and 'answer' not in json.dumps(st['decision'])
    assert req(base, f"/api/rooms/{code}?v={st['etag']}")[1] == {'same': True}
    req(base, f'/api/rooms/{code}/control', {'action': 'reveal'}, key=key)
    agg = req(base, f'/api/rooms/{code}')[1]['aggregate']; assert agg['n'] == 5 and sum(agg['counts']) == 5
    s, csv, h = req(base, f'/api/rooms/{code}/export.csv', key=key, raw=True); assert s == 200 and b'participant' in csv
    assert req(base, f'/api/rooms/{code}/export.csv')[0] == 403

def test_fifty_phones_polling_and_submitting(base):
    _, room, _ = req(base, '/api/rooms', {'title': 'load'}, client='inst2'); code, key = room['code'], room['secret']
    c = next(x for x in cl.CHALLENGES.values() if x['format'] == 'estimate')
    req(base, f'/api/rooms/{code}/control', {'action': 'open', 'challenge': c['id']}, key=key, client='inst2')
    lat = []
    def student(i):
        cid = f'load{i}'; t = req(base, f'/api/rooms/{code}/join', {}, client=cid)[1]['token']
        time.sleep(i * 0.01)  # phones join over half a second
        for _ in range(6):  # polling at 2 Hz, four times faster than the shipped client
            t0 = time.time(); s, _, _ = req(base, f'/api/rooms/{code}', client=cid); lat.append(time.time() - t0); assert s == 200
            time.sleep(0.5)
        s, r, _ = req(base, f'/api/rooms/{code}/responses', {'token': t, 'answer': c['estimate']['min'], 'confidence': 50}, client=cid)
        return s, r
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(50) as ex: res = list(ex.map(student, range(50)))
    elapsed = time.time() - t0
    assert all(s == 200 and r['accepted'] for s, r in res)
    assert req(base, f'/api/rooms/{code}', key=key, client='inst2')[1]['responses'] == 50
    lat.sort(); p95 = lat[int(len(lat) * .95)]
    print(f'\n50 clients x 6 polls + submit: {elapsed:.2f}s total, p95 poll latency {p95*1000:.0f} ms')
    assert p95 < 1.0

def test_abuse_limits(base):
    assert req(base, '/api/rooms/ZZZZZ/join', {}, client='x')[0] == 404
    big = urllib.request.Request(base + '/api/tutor', data=b'{"question":"' + b'a' * 9000 + b'"}', headers={'Content-Type': 'application/json'})
    with pytest.raises(urllib.error.HTTPError) as e: urllib.request.urlopen(big)
    assert e.value.code == 400
    bad = urllib.request.Request(base + '/api/rooms', data=b'not json', headers={'Content-Type': 'application/json'})
    with pytest.raises(urllib.error.HTTPError) as e: urllib.request.urlopen(bad)
    assert e.value.code == 400
    codes = [req(base, '/api/health', client='hammer')[0] for _ in range(60)]
    assert 429 in codes  # per-client read bucket

def test_tutor_endpoint_curated(base, tmp_path, monkeypatch):
    monkeypatch.setattr(app, 'STORE', cl.Store(tmp_path / 't.sqlite3'))
    s, r, _ = req(base, '/api/tutor', {'question': 'How would I test this in my company?', 'challenge': next(iter(cl.CHALLENGES)), 'client': 'abc'})
    assert s == 200 and r['answer'] and r['mode'] in ('curated', 'ai', 'cache')
    s, r, _ = req(base, '/api/tutor', {'question': 'Why?', 'challenge': {'id': 'x'}, 'client': 'abd'})
    assert s == 400   # review 29, m14: a non-string id was a 500

def test_served_pages_carry_no_answers(base):
    import re
    for p in ('/', '/classroom'):
        s, body, _ = req(base, p, raw=True)
        m = re.search(rb'<script>const BANK = (.*?);</script>', body, re.S); bank = json.loads(m.group(1))
        assert bank['public'] is True
        keys = set()
        def walk(o):
            if isinstance(o, dict): keys.update(o); [walk(v) for v in o.values()]
            elif isinstance(o, list): [walk(v) for v in o]
        walk(bank['challenges'])
        assert not keys & {'answer', 'multiAnswers', 'rankAnswer', 'rankTies', 'rankValues', 'target', 'truth', 'values', 'valueLabels', 'valueName', 'best', 'also', 'explain', 'answerTitle', 'why', 'chart', 'implication', 'follow', 'boundary'}, p
        # Review 3, B1/M1: no answer-bearing text anywhere in the page bytes (sources, themes, diagrams included).
        text = body.decode('utf-8'); leaks = []
        for c in cl.BANK['challenges']:
            if c['id'] not in cl.CHALLENGES: continue
            probes = [c['answerTitle'], c['explain'], c['implication']] + [f['a'] for f in c['follow']]
            probes += [cl.BANK['sources'][s]['takeaway'] for s in c['sources'] if cl.BANK['sources'][s].get('takeaway')]
            probes += [cl.BANK['sources'][s]['title'] for s in c['sources'] if cl.BANK['sources'][s].get('title') and cl.BANK['sources'][s]['title'] not in {r['title'] for r in app.public_bank()['bandPapers']}]   # review 13, M1: titles state findings; the landing page names the owner's papers on purpose (review 42, M-1)
            if 'dag' in c:
                probes += [c['dag']['alt']]
                leaks += [(c['id'], n['label']) for n in c['dag']['nodes'] if n.get('mask') and ('"label":' + json.dumps(n['label'], ensure_ascii=False)) in text]
            leaks += [(c['id'], x[:50]) for x in probes if x and json.dumps(x, ensure_ascii=False)[1:-1].replace('</', '<\\/') in text]
        leaks += [('theme', t['id']) for t in cl.BANK.get('themes', []) if json.dumps(t['principle'], ensure_ascii=False)[1:-1] in text]
        assert not leaks, (p, leaks[:8])

def test_class_lock_holds_evidence_until_revealed(base, tmp_path, monkeypatch):
    monkeypatch.setattr(app, 'STORE', cl.Store(tmp_path / 'lock.sqlite3'))
    c = next(x for x in cl.CHALLENGES.values() if x['format'] == 'forecast')
    other = next(x for x in cl.CHALLENGES.values() if x['id'] != c['id'])
    s, full, _ = req(base, '/api/reveal/' + c['id']); assert s == 200 and 'truth' in full['forecast']   # no class: practice is open
    _, room, _ = req(base, '/api/rooms', {'title': 'block'}, client='inst9'); key = room['secret']
    req(base, f"/api/rooms/{room['code']}/join", {}, client='stu1')                                     # a class with a participant locks evidence
    req(base, f"/api/rooms/{room['code']}/control", {'action': 'open', 'challenge': c['id']}, key=key, client='inst9')
    for cid in (c['id'], other['id']):
        assert req(base, '/api/reveal/' + cid, client='peek')[0] == 409, cid                             # nothing leaks, open or not
    lib = req(base, '/api/library', client='peek')[1]; assert lib['class_lock'] and not lib['challenges']
    t = req(base, '/api/tutor', {'question': 'How big is this effect in practice?', 'challenge': c['id'], 'client': 'peek'})[1]
    assert t['mode'] == 'locked' and 'truth' not in json.dumps(t)
    req(base, f"/api/rooms/{room['code']}/control", {'action': 'reveal'}, key=key, client='inst9')
    st = req(base, f"/api/rooms/{room['code']}", client='peek')[1]; assert st['evidence']['id'] == c['id']
    app.STORE._lock = None
    assert req(base, '/api/reveal/' + c['id'], client='peek')[0] == 200                                  # revealed decisions open up
    assert req(base, '/api/reveal/' + other['id'], client='peek')[0] == 409
    req(base, f"/api/rooms/{room['code']}/control", {'action': 'end'}, key=key, client='inst9'); app.STORE._lock = None
    assert req(base, '/api/reveal/' + other['id'], client='peek')[0] == 200                              # class over: practice returns

def test_join_can_be_closed(base, tmp_path, monkeypatch):
    monkeypatch.setattr(app, 'STORE', cl.Store(tmp_path / 'j.sqlite3'))
    _, room, _ = req(base, '/api/rooms', {'title': 'j'}, client='inst6')
    req(base, f"/api/rooms/{room['code']}/control", {'action': 'lockjoin'}, key=room['secret'], client='inst6')
    assert req(base, f"/api/rooms/{room['code']}/join", {}, client='late')[0] == 409

def test_instructor_bank_needs_key(base):
    _, room, _ = req(base, '/api/rooms', {'title': 'bank'}, client='inst8')
    assert req(base, f"/api/instructor/bank?code={room['code']}", client='inst8')[0] == 403
    s, d, _ = req(base, f"/api/instructor/bank?code={room['code']}", key=room['secret'], client='inst8'); assert s == 200 and 'answerTitle' in d['challenges'][0]

def test_public_host_requires_passcode(base, monkeypatch):
    monkeypatch.setattr(app, 'LOOPBACK', False); monkeypatch.setattr(app, 'PASSCODE', '')
    assert req(base, '/api/rooms', {'title': 'x'}, client='pub')[0] == 403
    monkeypatch.setattr(app, 'PASSCODE', 'sesame')
    assert req(base, '/api/rooms', {'title': 'x', 'passcode': 'nope'}, client='pub')[0] == 403
    assert req(base, '/api/rooms', {'title': 'x', 'passcode': 'sesame'}, client='pub')[0] == 201

def test_forwarded_for_uses_rightmost(base, monkeypatch):
    monkeypatch.setattr(app, 'TRUST_PROXY', True)
    h = app.Handler.__new__(app.Handler); h.headers = {'X-Forwarded-For': 'spoofed, 10.0.0.9'}; h.client_address = ('127.0.0.1', 1)
    assert h.ip() == '10.0.0.9'

def test_join_flood_limited(base):
    _, room, _ = req(base, '/api/rooms', {'title': 'flood'}, client='inst7')
    codes = [req(base, f"/api/rooms/{room['code']}/join", {}, client=f'f{i}')[0] for i in range(200)]
    assert codes[:120].count(200) == 120          # a full class behind one network joins at once (review 8)
    assert 429 in codes or 409 in codes           # a flood beyond the class cap is refused

def test_tutor_serves_a_class_behind_one_address(base, tmp_path, monkeypatch):
    """Review 10, M2: thirty students on one campus network, sending requests the way the game does."""
    monkeypatch.setattr(app, 'STORE', cl.Store(tmp_path / 'tut.sqlite3'))
    cid = next(iter(cl.CHALLENGES)); codes = []
    for i in range(30):
        r = urllib.request.Request(base + '/api/tutor', data=json.dumps({'question': 'How big is this effect in practice?', 'challenge': cid, 'client': f'stu{i}'}).encode(),
                                   headers={'Content-Type': 'application/json', 'X-Client-Id': f'stu{i}'}, method='POST')
        try: codes.append(urllib.request.urlopen(r).status)
        except urllib.error.HTTPError as e: codes.append(e.code)
    assert codes.count(200) == 30, codes


def test_source_takeaway_waits_for_every_sibling(base, tmp_path, monkeypatch):
    """Review 11, M3: a revealed decision's source note must not state an unrevealed sibling's answer."""
    monkeypatch.setattr(app, 'STORE', cl.Store(tmp_path / 'sib.sqlite3'))
    monkeypatch.setattr(app, 'LIMIT', app.Limiter())
    users = {}
    for c in cl.CHALLENGES.values():
        for s in c['sources']: users.setdefault(s, []).append(c['id'])
    sid, (a, b, *_) = next((s, u) for s, u in users.items() if len(u) > 1 and cl.BANK['sources'][s].get('takeaway'))
    _, room, _ = req(base, '/api/rooms', {'title': 'sib'}, client='inst8'); key = room['secret']
    req(base, f"/api/rooms/{room['code']}/join", {}, client='stu8')
    req(base, f"/api/rooms/{room['code']}/control", {'action': 'open', 'challenge': a}, key=key, client='inst8')
    req(base, f"/api/rooms/{room['code']}/control", {'action': 'reveal'}, key=key, client='inst8'); app.STORE._lock = None; app.STORE._open = None
    s, full, _ = req(base, '/api/reveal/' + a, client='peek8'); assert s == 200
    assert 'takeaway' not in full['sourceNotes'][sid], sid                                              # sibling b is still locked
    lib = req(base, '/api/library', client='peek8')[1]
    assert all('takeaway' not in x['sourceNotes'].get(sid, {}) for x in lib['challenges'])
    req(base, f"/api/rooms/{room['code']}/control", {'action': 'end'}, key=key, client='inst8'); app.STORE._lock = None


def test_open_question_stays_held_when_the_console_goes_quiet(base, tmp_path, monkeypatch):
    """Review 11, minor 6: if the instructor's laptop sleeps, the open question must not open up."""
    monkeypatch.setattr(app, 'STORE', cl.Store(tmp_path / 'quiet.sqlite3'))
    monkeypatch.setattr(app, 'LIMIT', app.Limiter())
    c = next(iter(cl.CHALLENGES.values()))
    _, room, _ = req(base, '/api/rooms', {'title': 'quiet'}, client='inst7'); key = room['secret']
    req(base, f"/api/rooms/{room['code']}/join", {}, client='stu7')
    req(base, f"/api/rooms/{room['code']}/control", {'action': 'open', 'challenge': c['id']}, key=key, client='inst7')
    monkeypatch.setattr(cl, 'CLASS_LOCK_IDLE_MIN', 0); app.STORE._lock = None; app.STORE._open = None
    assert app.STORE.class_lock()[0] is False                                                          # the console went quiet
    assert req(base, '/api/reveal/' + c['id'], client='peek7')[0] == 409
    req(base, f"/api/rooms/{room['code']}/control", {'action': 'end'}, key=key, client='inst7')


def test_served_prompts_have_no_undefined(base):
    """Review 16, M1: the served page must give every format the fields its prompts need (no 'undefined' or 'null' in copy)."""
    import re
    s, body, _ = req(base, '/', raw=True)
    bank = json.loads(re.search(rb'<script>const BANK = (.*?);</script>', body, re.S).group(1))
    est = [c for c in bank['challenges'] if c['format'] == 'estimate']
    assert est and all(isinstance(c['estimate'].get('tolerance'), (int, float)) for c in est)


def test_open_decision_holds_its_same_paper_siblings(base, tmp_path, monkeypatch):
    """Review 18, minor 10: after an idle lapse the open decision's siblings stay held too."""
    monkeypatch.setattr(app, 'STORE', cl.Store(tmp_path / 'sib2.sqlite3')); monkeypatch.setattr(app, 'LIMIT', app.Limiter())
    users = {}
    for c in cl.CHALLENGES.values():
        for s in c['sources']: users.setdefault(s, []).append(c['id'])
    a, b = next(u for u in users.values() if len(u) > 1)[:2]
    _, room, _ = req(base, '/api/rooms', {'title': 'sib2'}, client='inst6'); key = room['secret']
    req(base, f"/api/rooms/{room['code']}/join", {}, client='stu6')
    req(base, f"/api/rooms/{room['code']}/control", {'action': 'open', 'challenge': a}, key=key, client='inst6')
    monkeypatch.setattr(cl, 'CLASS_LOCK_IDLE_MIN', 0); app.STORE._lock = None; app.STORE._open = None
    assert req(base, '/api/reveal/' + b, client='peek6')[0] == 409
    req(base, f"/api/rooms/{room['code']}/control", {'action': 'end'}, key=key, client='inst6')


def test_instructor_controls_survive_a_student_flood(base, monkeypatch):
    """Review 21, minor 10: students exhausting the per-IP write bucket do not throttle the instructor."""
    monkeypatch.setattr(app, 'LIMIT', app.Limiter())
    _, room, _ = req(base, '/api/rooms', {'title': 'nat'}, client='instN')
    code, key = room['code'], room.get('key') or room.get('secret') or room.get('adminKey')
    statuses = [req(base, f'/api/rooms/{code}/responses', {'token': 'x', 'answer': 0}, client=f's{i}')[0] for i in range(400)]
    assert 429 in statuses                       # the network's student bucket is spent
    assert req(base, f'/api/rooms/{code}/control', {'action': 'end'}, key=key, client='instN')[0] == 200


def test_random_code_joins_are_capped_per_address(base, monkeypatch):
    """Audit 35, m1: joins have their own bucket, but an address trying random codes is still capped."""
    import random, string
    monkeypatch.setattr(app, 'LIMIT', app.Limiter())
    codes = [req(base, f"/api/rooms/{''.join(random.choices(string.ascii_uppercase, k=5))}/join", {}, client=f'r{i}')[0] for i in range(400)]
    assert 429 in codes, codes[-5:]


def test_a_full_class_joins_then_answers_behind_one_address(base, tmp_path, monkeypatch):
    """Review 28, m12: 120 joins from one network do not use up the answer budget."""
    monkeypatch.setattr(app, 'STORE', cl.Store(tmp_path / 'full.sqlite3')); monkeypatch.setattr(app, 'LIMIT', app.Limiter())
    _, room, _ = req(base, '/api/rooms', {'title': 'full'}, client='inst9'); code, key = room['code'], room['secret']
    c = next(x for x in cl.CHALLENGES.values() if x['format'] == 'choice')
    assert req(base, f'/api/rooms/{code}/control', {'action': 'open', 'challenge': c['id']}, key=key, client='inst9')[0] == 200
    joins = [req(base, f'/api/rooms/{code}/join', {}, client=f'j{i}') for i in range(120)]
    assert [s for s, _, _ in joins].count(200) == 120
    sub = [req(base, f'/api/rooms/{code}/responses', {'token': b['token'], 'answer': 0, 'confidence': 60}, client=f'j{i}')[0] for i, (_, b, _) in enumerate(joins)]
    assert sub.count(200) == 120, sub.count(429)


def test_cut_off_body_is_a_400_not_a_500(base):
    """Review 30, m16: a body shorter than its Content-Length returned 500."""
    import socket
    host, port = base.rsplit('/', 1)[1].split(':')
    s = socket.create_connection((host, int(port)), timeout=20)
    s.sendall(b'POST /api/tutor HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: 60\r\n\r\n{"question": "wh')
    s.shutdown(socket.SHUT_WR); data = s.recv(200); s.close()
    assert data.startswith(b'HTTP/1.') and b' 400 ' in data.split(b'\r\n')[0], data[:80]


def test_public_bank_carries_no_in_band_sample(base):
    """Review 30, optional 3: the served bank drops an estimate's sample when it prints a number inside the scoring band (judg09, bz04)."""
    s, r, _ = req(base, '/api/challenges')
    by = {c['id']: c for c in r['challenges']}
    for cid in ('judg09', 'bz04'):
        if cid in by: assert 'n' not in (by[cid].get('study') or {}), cid


def test_console_reads_have_their_own_bucket(base):
    """Review 32, m17: when phones on one address exhaust the shared read bucket, the instructor's console still reads."""
    app.LIMIT.b.clear()   # earlier tests in the module spend the create bucket
    _, room, _ = req(base, '/api/rooms', {'title': 'bucket'}, client='inst9'); key = room['secret']
    app.LIMIT.b[('127.0.0.1', 'ip_read')] = [0.0, __import__('time').time() + 5]   # the address's shared read bucket is empty for the next few seconds
    s_student = req(base, f"/api/rooms/{room['code']}", client='phone9')[0]
    s_console = req(base, f"/api/rooms/{room['code']}", key=key, client='inst9')[0]
    s_forged = req(base, f"/api/rooms/{room['code']}", key='not-the-key', client='phone10')[0]
    assert s_student == 429 and s_console == 200 and s_forged == 429, (s_student, s_console, s_forged)   # audit 43: a forged key falls through to the shared bucket
    app.LIMIT.b.pop(('127.0.0.1', 'ip_read'), None)

def test_an_answer_for_an_earlier_decision_is_refused(base):
    """Audit 49, M1: a late retry names its decision, so it is never filed under the next one."""
    s, room, _ = req(base, '/api/rooms', {'title': 'Moved on'}); code, key = room['code'], room['secret']
    a, b = [x for x in cl.CHALLENGES.values() if x['format'] == 'choice'][:2]
    req(base, f'/api/rooms/{code}/control', {'action': 'open', 'challenge': a['id']}, key=key, client='mo-i')
    t = req(base, f'/api/rooms/{code}/join', {}, client='mo1')[1]['token']
    req(base, f'/api/rooms/{code}/control', {'action': 'open', 'challenge': b['id']}, key=key, client='mo-i')
    s, d, _ = req(base, f'/api/rooms/{code}/responses', {'token': t, 'challenge': a['id'], 'answer': 0, 'confidence': 60}, client='mo1')
    assert s == 409 and 'moved on' in d['error']
    assert req(base, f'/api/rooms/{code}/responses', {'token': t, 'challenge': b['id'], 'answer': 0, 'confidence': 60}, client='mo1')[1]['accepted']

def test_malformed_open_is_a_400(base):
    """Review 37, m10: an object as the decision id is refused cleanly."""
    s, room, _ = req(base, '/api/rooms', {'title': 'Bad open'})
    assert req(base, f"/api/rooms/{room['code']}/control", {'action': 'open', 'challenge': {'x': 1}}, key=room['secret'], client='bo1')[0] == 400


def test_served_page_does_not_join_a_dimant_paper_to_its_decision():
    """Review 56, m-10: the list of the owner's papers has no source id, and a decision's source has no link or DOI until its evidence is open."""
    bank = app.public_bank()
    dimant = [sid for sid, s in cl.BANK['sources'].items() if 'Dimant' in (s.get('authors_full') or s['authors'])]
    assert dimant and all('url' not in bank['sources'][sid] and 'doi' not in bank['sources'][sid] for sid in dimant)
    assert len(bank['bandPapers']) >= 15 and all(set(r) == {'title', 'url', 'year'} for r in bank['bandPapers'])
    assert 'bandTitles' not in bank


def test_sequence_names_and_room_results_over_http(base):
    """Cambridge build: a room created from a session sequence, names at join and later, results for the console only."""
    s, room, _ = req(base, '/api/rooms', {'title': 'EMBA', 'preset': 'cambridge-emba-2027'}, client='inst-seq'); assert s == 201 and room['preset'] == 'cambridge-emba-2027'
    code, key = room['code'], room['secret']
    j = req(base, f'/api/rooms/{code}/join', {'name': 'Helena\u202e<b>'}, client='seq1')[1]
    assert j['name'] == 'Helena <b>' and j['edition'] == 'cambridge'
    k = req(base, f'/api/rooms/{code}/join', {}, client='seq2')[1]
    assert req(base, f'/api/rooms/{code}/name', {'token': k['token'], 'name': 'J. Okafor'}, client='seq2')[1]['name'] == 'J. Okafor'
    assert req(base, f'/api/rooms/{code}/name', {'token': 'forged', 'name': 'X'}, client='seq3')[0] == 403
    assert req(base, f'/api/rooms/{code}/name', {'token': k['token'], 'name': {'a': 1}}, client='seq2')[0] == 400
    st = req(base, f'/api/rooms/{code}')[1]; assert st['sequence'][0] == 'civic-wallet-rank' and 'revealed' not in st
    c = cl.CHALLENGES['civic-wallet-rank']
    assert req(base, f'/api/rooms/{code}/control', {'action': 'results'}, key=key, client='inst-seq')[0] == 409
    req(base, f'/api/rooms/{code}/control', {'action': 'open', 'challenge': c['id']}, key=key, client='inst-seq')
    req(base, f'/api/rooms/{code}/responses', {'token': j['token'], 'answer': c['rankAnswer']}, client='seq1')
    req(base, f'/api/rooms/{code}/control', {'action': 'reveal'}, key=key, client='inst-seq')
    s, st, _ = req(base, f'/api/rooms/{code}/control', {'action': 'results'}, key=key, client='inst-seq'); assert s == 200 and st['phase'] == 'results'
    pub = req(base, f'/api/rooms/{code}', client='seq1')[1]
    assert pub['phase'] == 'results' and 'scoreboard' not in pub and 'Helena' not in json.dumps(pub)   # names never reach the phones
    adm = req(base, f'/api/rooms/{code}', key=key, client='inst-seq')[1]
    assert adm['scoreboard']['top'][0]['name'] == 'Helena <b>' and adm['scoreboard']['decisions'][0]['share'] == 100
    req(base, f'/api/rooms/{code}/control', {'action': 'end'}, key=key, client='inst-seq')


def test_results_hand_each_phone_its_own_average_and_no_one_elses(base):
    """Loop 4: the poll carries the participant's token; the results answer includes that person's own record only, matching the console's top three."""
    s, room, _ = req(base, '/api/rooms', {'title': 'Own average'}); code, key = room['code'], room['secret']
    c = next(x for x in cl.CHALLENGES.values() if x['format'] == 'choice')
    a = req(base, f'/api/rooms/{code}/join', {}, client='own1')[1]; b = req(base, f'/api/rooms/{code}/join', {}, client='own2')[1]
    req(base, f'/api/rooms/{code}/control', {'action': 'open', 'challenge': c['id']}, key=key)
    req(base, f'/api/rooms/{code}/responses', {'token': a['token'], 'answer': c['answer']}, client='own1')
    req(base, f'/api/rooms/{code}/responses', {'token': b['token'], 'answer': (c['answer'] + 1) % len(c['options'])}, client='own2')
    req(base, f'/api/rooms/{code}/control', {'action': 'reveal'}, key=key); req(base, f'/api/rooms/{code}/control', {'action': 'results'}, key=key)
    def poll(token):
        r = urllib.request.Request(base + f'/api/rooms/{code}', headers={'X-Client-Id': 'own-poll', 'X-Room-Token': token}); return json.loads(urllib.request.urlopen(r, timeout=10).read())
    assert poll(a['token'])['mine'] == {'average': 100, 'answered': 1, 'matched': 1, 'room': 50, 'right': {'ai09': [1, 2]}, 'sure': [0, 0, 80]} and poll(b['token'])['mine'] == {'average': 0, 'answered': 1, 'matched': 0, 'room': 50, 'right': {'ai09': [1, 2]}, 'sure': [0, 0, 80]}
    assert 'mine' not in poll('forged') and 'mine' not in req(base, f'/api/rooms/{code}')[1] and 'mine' not in req(base, f'/api/rooms/{code}', key=key)[1]

def test_a_second_lock_returns_the_stored_answer_and_the_poll_names_it(base):
    """Loop 6, M-5: a second answer is ignored, the server hands back the first one, and a reloaded laptop's poll carries it."""
    s, room, _ = req(base, '/api/rooms', {'title': 'Reload'}); code, key = room['code'], room['secret']
    c = next(x for x in cl.CHALLENGES.values() if x['format'] == 'rank'); n = len(c['options'])
    first, second = list(range(n)), list(reversed(range(n)))
    t = req(base, f'/api/rooms/{code}/join', {}, client='rl1')[1]['token']; poll = lambda cl_='rl1': json.loads(urllib.request.urlopen(urllib.request.Request(base + f'/api/rooms/{code}', headers={'X-Client-Id': cl_, 'X-Room-Token': t}), timeout=10).read())
    req(base, f'/api/rooms/{code}/control', {'action': 'open', 'challenge': c['id']}, key=key, client='rl-i')
    assert 'my_answer' in poll() and poll()['my_answer']['answer'] is None   # nothing stored yet
    d = req(base, f'/api/rooms/{code}/responses', {'token': t, 'challenge': c['id'], 'answer': first}, client='rl1')[1]
    assert d['accepted'] and d['answer'] == first
    d = req(base, f'/api/rooms/{code}/responses', {'token': t, 'challenge': c['id'], 'answer': second}, client='rl1')[1]
    assert not d['accepted'] and d['answer'] == first and d['message'] == 'You already answered this decision'
    assert poll()['my_answer']['answer'] == first
    other = req(base, f'/api/rooms/{code}/join', {}, client='rl2')[1]['token']
    r = urllib.request.Request(base + f'/api/rooms/{code}', headers={'X-Client-Id': 'rl2', 'X-Room-Token': other})
    assert json.loads(urllib.request.urlopen(r, timeout=10).read())['my_answer']['answer'] is None   # one person's answer never reaches another
    assert 'my_answer' not in json.loads(urllib.request.urlopen(urllib.request.Request(base + f'/api/rooms/{code}', headers={'X-Client-Id': 'rl3'}), timeout=10).read())   # no token, no answer

def test_the_class_answers_at_both_of_its_own_addresses_and_at_no_other(base, monkeypatch):
    A, B = 'https://one-a.trycloudflare.com', 'https://two-b.trycloudflare.com'
    monkeypatch.setattr(app, 'PASSCODE', 'p' * 12); monkeypatch.setattr(app, 'LINKS', {'all': [], 'short': '', 'public': '', 'v': 0})
    d = {'all': [A, B, 'https://evil.example', 'http://one-a.trycloudflare.com'], 'public': A, 'short': 'eugendimant.github.io/go'}
    assert req(base, '/api/links', d)[0] == 404 and req(base, '/api/links', {**d, 'passcode': 'p' * 12})[0] == 200 and app.LINKS['all'] == [A, B]
    s = req(base, '/api/rooms', {'title': 'x', 'passcode': 'p' * 12})[1]; path = f"/api/rooms/{s['code']}"
    def ask(origin, method='GET', p=path):
        with urllib.request.urlopen(urllib.request.Request(base + p, headers={'Origin': origin, 'X-Client-Id': 'c'}, method=method), timeout=10) as r: return r.headers.get('Access-Control-Allow-Origin')
    assert ask(B) == B and ask(B, 'OPTIONS') == B and ask('https://evil.example') is None and ask('https://evil.example', 'OPTIONS') is None and ask(B, p='/api/health') is None
    class Stay(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a): return None
    def door(p, **h):   # the bare address of the public link leads into the class, on the presenter's own laptop the front page stays
        try: return urllib.request.build_opener(Stay).open(urllib.request.Request(base + p, headers=h), timeout=10).status
        except urllib.error.HTTPError as e: return e.code, e.headers['Location']
    assert door('/', Host=A[8:]) == 200
    req(base, '/api/links', {**d, 'code': s['code'], 'passcode': 'p' * 12})
    assert door('/', Host=A[8:]) == (302, f"/?room={s['code']}&edition=cambridge") and door('/?room=ZZZZZ', Host=A[8:]) == 200 and door('/') == 200
    mine, room = req(base, path, key=s['secret'])[1], req(base, path)[1]
    assert mine['short'] == 'eugendimant.github.io/go' and mine['public'] == A and room['links'] == [A, B] and 'short' not in room and 'public' not in room
    req(base, '/api/links', {**d, 'code': s['code'], 'passcode': 'p' * 12, 'stuck': True}); assert req(base, path, key=s['secret'])[1]['stuck'] is True and 'stuck' not in req(base, path)[1]   # only the presenter hears that no link gets out
