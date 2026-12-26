"""Classroom store: lifecycle, permissions, validation, concurrency, aggregates, export, retention."""
import concurrent.futures, json, time
import pytest
from server import classroom as cl
from conftest import BANK

def pick(fmt):
    return next(c for c in cl.CHALLENGES.values() if c['format'] == fmt)

@pytest.fixture
def store(tmp_path): return cl.Store(tmp_path / 't.sqlite3')

def test_lifecycle_and_permissions(store):
    s = store.create('MBA 610'); code, key = s['code'], s['secret']
    assert len(code) == 5 and store.state(code)['phase'] == 'lobby'
    with pytest.raises(cl.Forbidden): store.control(code, 'wrong', 'open', pick('choice')['id'])
    p = store.join(code)
    with pytest.raises(cl.Conflict): store.submit(code, p['token'], 0, 50)  # nothing open
    c = pick('choice'); store.control(code, key, 'open', c['id'])
    assert store.submit(code, p['token'], c['answer'], 80)['accepted']
    assert not store.submit(code, p['token'], c['answer'], 80)['accepted']  # one answer per decision
    assert 'aggregate' not in store.state(code)  # hidden until reveal
    store.control(code, key, 'reveal')
    agg = store.state(code)['aggregate']; assert agg['n'] == 1 and agg['shareCorrect'] == 100
    with pytest.raises(cl.Conflict): store.submit(code, store.join(code)['token'], 0, 50)  # closed after reveal
    with pytest.raises(cl.Forbidden): store.submit(code, 'not-a-token', 0, 50)

def test_validation_every_format(store):
    s = store.create(); code, key = s['code'], s['secret']; tok = store.join(code)['token']
    bad = {'choice': 99, 'causal': -1, 'multi': [0, 0], 'estimate': 1e12, 'forecast': 101, 'rank': [0, 0, 1], 'allocate': [100, 100, 0], 'delegate': ['x']}
    for fmt, b in bad.items():
        c = pick(fmt); store.control(code, key, 'open', c['id'])
        with pytest.raises(cl.ClassroomError): store.submit(code, tok, b, 50)

def test_fifty_concurrent_students(store):
    s = store.create(); code, key = s['code'], s['secret']; c = pick('estimate'); store.control(code, key, 'open', c['id'])
    toks = [store.join(code)['token'] for _ in range(50)]
    lo, hi = c['estimate']['min'], c['estimate']['max']
    with concurrent.futures.ThreadPoolExecutor(50) as ex:
        res = list(ex.map(lambda i: store.submit(code, toks[i], lo + (hi - lo) * i // 49, 60), range(50)))
    assert all(r['accepted'] for r in res) and store.state(code, admin=True)['responses'] == 50
    store.control(code, key, 'reveal'); a = store.state(code)['aggregate']
    assert a['n'] == 50 and sum(a['hist']) == 50 and a['median'] is not None

def test_aggregate_shapes(store):
    s = store.create(); code, key = s['code'], s['secret']; toks = [store.join(code)['token'] for _ in range(3)]
    for fmt in ('choice', 'multi', 'forecast', 'rank', 'allocate', 'delegate'):
        c = pick(fmt); store.control(code, key, 'open', c['id'])
        for t in toks:
            r = {'choice': lambda: 0, 'multi': lambda: [0, 1], 'forecast': lambda: 70, 'rank': lambda: list(range(len(c['options']))),
                 'allocate': lambda: [c['allocate']['total']] + [0] * (len(c['options']) - 1), 'delegate': lambda: [0] * len(c['delegate']['tasks'])}[fmt]()
            assert store.submit(code, t, r, 50)['accepted']
        store.control(code, key, 'reveal'); a = store.state(code)['aggregate']; assert a['n'] == 3
        key_field = {'choice': 'counts', 'multi': 'counts', 'forecast': 'hist', 'rank': 'meanPosition', 'allocate': 'meanShare', 'delegate': 'taskCounts'}[fmt]
        assert key_field in a, (fmt, a)

def test_export_is_admin_only_and_safe(store):
    s = store.create(); code, key = s['code'], s['secret']; c = pick('choice'); store.control(code, key, 'open', c['id'])
    store.submit(code, store.join(code)['token'], 0, 50)
    with pytest.raises(cl.Forbidden): store.export_csv(code, 'nope')
    out = store.export_csv(code, key); assert out.splitlines()[0].startswith('participant,') and 'P001' in out
    assert 'answer_text' in out.splitlines()[0] and len(out.splitlines()[1].split(',')) >= 10
    assert 'token' not in out.lower()

def test_retention_purge(store, monkeypatch):
    s = store.create(); monkeypatch.setattr(cl, 'RETENTION_HOURS', 0.0)
    time.sleep(0.01); assert store.purge() >= 1
    with pytest.raises(cl.NotFound): store.state(s['code'])

def test_end_deletes_everything(store):
    s = store.create(); store.join(s['code']); store.control(s['code'], s['secret'], 'end')
    with pytest.raises(cl.NotFound): store.state(s['code'])

def test_public_challenge_hides_answers():
    for c in cl.CHALLENGES.values():
        keys = set()
        def walk(o):
            if isinstance(o, dict): keys.update(o); [walk(v) for v in o.values()]
            elif isinstance(o, list): [walk(v) for v in o]
        walk(cl.public_challenge(c))
        assert not keys & {'answer', 'multiAnswers', 'rankAnswer', 'target', 'truth', 'values', 'valueLabels', 'why', 'explain', 'answerTitle', 'implication', 'boundary', 'follow', 'chart'}, c['id']   # tolerance is served: the band defines a hit in the confidence prompt and says nothing about the target

def test_class_lock_with_two_classes(tmp_path):
    """Review 3, minor 13: a decision revealed in one class stays locked for another class that has not revealed it."""
    s = cl.Store(tmp_path / 'two.sqlite3'); ids = list(cl.CHALLENGES)[:2]
    a = s.create('A'); b = s.create('B')
    for x in (a, b): s.join(x['code'])
    s.control(a['code'], a['secret'], 'open', ids[0]); s.control(a['code'], a['secret'], 'reveal'); s._lock = None
    locked, allowed = s.class_lock(); assert locked and ids[0] not in allowed
    s.control(b['code'], b['secret'], 'open', ids[0]); s.control(b['code'], b['secret'], 'reveal'); s._lock = None
    assert ids[0] in s.class_lock()[1]

def test_lock_lapses_when_class_idle_and_reopen_unreleases(tmp_path, monkeypatch):
    """Review 4, M4 and minor 10: an abandoned class stops blocking practice; reopening a decision locks it again."""
    s = cl.Store(tmp_path / 'idle.sqlite3'); cid = list(cl.CHALLENGES)[0]
    a = s.create('A'); s.join(a['code'])
    s.control(a['code'], a['secret'], 'open', cid); s.control(a['code'], a['secret'], 'reveal'); s._lock = None
    assert cid in s.class_lock()[1]
    s.control(a['code'], a['secret'], 'open', cid); s._lock = None
    assert cid not in s.class_lock()[1]
    db = s.db(); db.execute('UPDATE sessions SET touched=?, beat=?', (cl.time.time() - 21 * 60, cl.time.time() - 21 * 60)); db.commit(); s._lock = None
    assert s.class_lock()[0] is False

def test_student_join_does_not_revive_the_lock(tmp_path):
    """Review 5, M4: only instructor activity keeps a class locking evidence."""
    s = cl.Store(tmp_path / 'grief.sqlite3'); a = s.create('A'); s.join(a['code'])
    db = s.db(); db.execute('UPDATE sessions SET beat=?', (cl.time.time() - 30 * 60,)); db.commit(); s._lock = None
    assert s.class_lock()[0] is False
    s.join(a['code']); s._lock = None
    assert s.class_lock()[0] is False
    s.state(a['code'], admin=True); s._lock = None
    assert s.class_lock()[0] is True


# ---- Cambridge build: session sequence, display names, the room's results ----

def test_preset_sequence_exists_and_is_ordered():
    p = cl.PRESETS['cambridge-emba-2027']
    assert p['title'] == 'Your judgement against the evidence' and p.get('edition') == 'cambridge'
    want = ['civic-wallet-rank', 'civic-wallet-experts', 'dimant-proximity-estimate', 'misperceived-norms-support', 'room-mirror-poll', 'dimant-polarizednorms-choice',
            'mm-class-dilemma-poll', 'mm-class-dilemma-ai-poll', 'dimant-observability-choice', 'bz08', 'dimant-deviant-choice', 'own-fix-poll']
    assert p['ids'] == want   # every id is a live decision, in the owner's order
    assert [x['id'] for x in BANK['presets'] if x['id'] == p['id']] and all(i in cl.CHALLENGES for i in BANK['presets'][0]['ids'])

def test_preset_reveals_never_state_a_later_answer():
    """The path gate's leak rule, applied to every session sequence: nothing revealed earlier states a later decision's key number."""
    import re
    nums = lambda t: set(re.findall(r'\d+(?:\.\d+)?%|\d+\.\d+|\d{2,}(?:,\d{3})*', t))
    bad = []
    for p in cl.PRESETS.values():
        for j, cj in enumerate(p['ids']):
            c = cl.CHALLENGES[cj]; key = nums(c['answerTitle']) | ({f"{c['estimate']['target']:g}"} if c['format'] == 'estimate' else set())
            for ci in p['ids'][:j]:
                e = cl.CHALLENGES[ci]; text = ' '.join([e['explain'], e['implication'], e['answerTitle']] + [f['a'] for f in e['follow']])
                hit = {k for k in key if re.search(r'(?<![\d.])' + re.escape(k) + r'(?![\d])', text)}
                if hit: bad.append((p['id'], ci, cj, hit))
    assert not bad, bad

def test_sequence_is_loaded_and_reported(store):
    s = store.create('x', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
    st = store.state(code, admin=True)
    assert st['preset'] == 'cambridge-emba-2027' and st['sequence'] == cl.PRESETS['cambridge-emba-2027']['ids'] and st['edition'] == 'cambridge' and st['revealed'] == []
    assert 'revealed' not in store.state(code)   # the console's bookkeeping stays on the console
    assert store.create('y', 'no-such-preset')['preset'] == ''
    code2, key2 = (lambda d: (d['code'], d['secret']))(store.create('z'))
    store.control(code2, key2, 'preset', 'cambridge-emba-2027'); assert store.state(code2, admin=True)['preset'] == 'cambridge-emba-2027'
    store.control(code2, key2, 'preset', ''); assert 'preset' not in store.state(code2, admin=True)
    with pytest.raises(cl.ClassroomError): store.control(code2, key2, 'preset', 'nope')
    with pytest.raises(cl.ClassroomError): store.control(code2, key2, 'preset', {'x': 1})
    assert store.join(code)['edition'] == 'cambridge' and store.join(code2)['edition'] == ''

def test_display_names_are_cleaned_and_limited(store):
    code = store.create()['code']
    cases = {'Helena': 'Helena', '  J.   Okafor  ': 'J. Okafor', 'A\u202eB\u200bC\x00D\x07': 'A B C D', 'x' * 40: 'x' * 24 + '\u2026', 'Jonathan Feather Smith': 'Jonathan Feather Smith', 'Maximilian Alexander': 'Maximilian Alexander', 'Alexandria Konstantinopoulou': 'Alexandria\u2026', 'Dr. Maximilian von Habsburg': 'Dr. Maximilian von\u2026', 'Alexandria Konstantin': 'Alexandria Konstantin',
             '<img src=x onerror=1>': '<img src=x onerror=1>', '<img src=x onerror=alert(1)>': '<img src=x\u2026', 'Z\u0337\u0322\u0321a': 'Z\u0337a', '\n\t': '', 'Zoë': 'Zoë'}
    for raw, want in cases.items():
        assert store.join(code, raw)['name'] == want, (raw, store.join(code, raw)['name'])
    assert store.join(code, 12345)['name'] == '' and store.join(code, ['a'])['name'] == ''
    p = store.join(code); assert store.set_name(code, p['token'], '  Ana  ')['name'] == 'Ana'
    with pytest.raises(cl.Forbidden): store.set_name(code, 'not-a-token', 'Mallory')
    with pytest.raises(cl.ClassroomError): store.set_name(code, p['token'], {'a': 1})
    assert store.set_name(code, p['token'], '')['name'] == ''

def test_room_results_over_revealed_decisions_with_skips(store):
    s = store.create('x', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
    a, b, c3 = store.join(code, 'Ana'), store.join(code), store.join(code, 'Cy')
    with pytest.raises(cl.Conflict): store.control(code, key, 'results')   # nothing revealed yet
    ch = cl.CHALLENGES['dimant-deviant-choice']; wrong = next(i for i in range(len(ch['options'])) if i != ch['answer'])
    store.control(code, key, 'open', ch['id'])
    store.submit(code, a['token'], ch['answer']); store.submit(code, b['token'], wrong); store.submit(code, c3['token'], wrong)
    with pytest.raises(cl.Conflict): store.control(code, key, 'results')   # an open decision is revealed first
    store.control(code, key, 'reveal')
    fc = cl.CHALLENGES['bz08']; store.control(code, key, 'open', fc['id'])   # Cy skips this one
    store.submit(code, a['token'], 90 if fc['forecast']['truth'] else 10); store.submit(code, b['token'], 90 if fc['forecast']['truth'] else 10)
    store.control(code, key, 'reveal')
    est = cl.CHALLENGES['misperceived-norms-support']; store.control(code, key, 'open', est['id'])   # opened, never revealed: not counted
    store.submit(code, a['token'], est['estimate']['min']); store.control(code, key, 'close')
    with pytest.raises(cl.Conflict): store.control(code, key, 'results')
    store.control(code, key, 'reveal')
    st = store.control(code, key, 'results'); sb = st['scoreboard']
    assert st['phase'] == 'results' and sb['n_decisions'] == 3 and sb['participants'] == 3
    D = {d['id']: d for d in sb['decisions']}
    assert D[ch['id']]['share'] == 33 and D[ch['id']]['n'] == 3 and D[fc['id']]['n'] == 2 and D[est['id']]['n'] == 1
    m = D[ch['id']]['miss']; assert m and m['pct'] == 67
    text = ''.join(t for _, t in m['parts']); assert text.startswith('67% of this room chose ' + cl._q(ch['options'][wrong])) and ('The study found ' + cl._q(ch['options'][ch['answer']])) in text   # options set off in quotation marks (loop 8)
    assert D[fc['id']]['miss'] is None and D[fc['id']]['share'] == 100
    assert sb['misses'][0] in (ch['id'], est['id']) and sb['biggestMiss'] == est['id'] and D[est['id']]['evidence'] == est['answerTitle']
    top = {p['number']: p for p in sb['top']}
    assert top[a['number']]['name'] == 'Ana' and top[a['number']]['answered'] == 3 and top[c3['number']]['answered'] == 1
    assert sb['top'][0]['number'] == a['number']
    from server import scoring
    all_s = [1.0, 0.0, 0.0, scoring.score(fc, 90 if fc['forecast']['truth'] else 10)['score'] * 2, scoring.score(est, est['estimate']['min'])['score']]
    assert sb['meanScore'] == round(100 * sum(all_s) / 6)
    assert 'scoreboard' not in store.state(code) and 'scoreboard' in store.state(code, admin=True)   # names and totals reach the console only
    store.control(code, key, 'end')
    assert not store.db().execute('SELECT COUNT(*) FROM participants WHERE code=?', (code,)).fetchone()[0]   # names go with the session

def test_skipping_a_forecast_never_tops_the_room(store):
    """Round 2 review B1: a confident wrong forecast scores 0, so the top three put everyone who answered more
    decisions first and then rank by the average per answered decision, which is what the projector shows."""
    s = store.create('x', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
    full, skip = store.join(code, 'Full'), store.join(code, 'Skip')
    ch = cl.CHALLENGES['dimant-deviant-choice']; store.control(code, key, 'open', ch['id'])
    store.submit(code, full['token'], ch['answer']); store.submit(code, skip['token'], ch['answer']); store.control(code, key, 'reveal')
    fc = cl.CHALLENGES['bz08']; store.control(code, key, 'open', fc['id'])
    store.submit(code, full['token'], 0 if fc['forecast']['truth'] else 100); store.control(code, key, 'reveal')   # sure and wrong: 0
    sb = store.control(code, key, 'results')['scoreboard']
    assert [p['name'] for p in sb['top']] == ['Full', 'Skip']
    assert sb['top'][0]['average'] == 50 and sb['top'][1]['average'] == 100 and sb['top'][0]['answered'] == 2

def test_consensus_miss_for_each_format_in_the_sequence():
    """A miss line is written only when more than half the room gave the same answer and the evidence says otherwise."""
    rank = cl.CHALLENGES['civic-wallet-rank']; start = cl.rank_start(rank); wrong_first = [i for i in range(3) if i != rank['rankAnswer'][0] and i != start[0]][0]
    r = cl.popular(rank, [[wrong_first] + [i for i in range(3) if i != wrong_first]] * 3 + [rank['rankAnswer']])
    assert r['miss'] and 'first. The study ranked ' in ''.join(t for _, t in r['miss']['parts'])
    kept = cl.popular(rank, [start] * 4)   # a room that keeps the opening order has made no pick: the default is never reported as the room's consensus miss (loop 3)
    assert cl.popular(rank, [start] * 3 + [rank['rankAnswer']])['popular']['text'] == rank['options'][rank['rankAnswer'][0]]   # unmoved opening orders are not a pick: only the moved order is counted (loop 8)
    assert cl.popular(rank, [start] * 5)['popular'] is None
    assert kept['miss'] is None and kept['gap'] is None
    fc = cl.CHALLENGES['civic-wallet-experts']; bad = 10 if fc['forecast']['truth'] else 90
    assert cl.popular(fc, [bad, bad, 50])['miss']['pct'] == 67 and cl.popular(fc, [bad, 100 - bad])['miss'] is None   # half is not most
    e = cl.CHALLENGES['dimant-proximity-estimate']['estimate']
    r = cl.popular(cl.CHALLENGES['dimant-proximity-estimate'], [e['max']] * 3)
    assert r['miss'] and ''.join(t for _, t in r['miss']['parts']).endswith(f"estimated more than {e['tolerance']:g} above the study’s {e['target']:g}.") and r['popular']['label'] == 'Middle guess'
    assert cl.popular(cl.CHALLENGES['dimant-proximity-estimate'], [e['target']] * 3)['miss'] is None
    multi = cl.CHALLENGES['biz05']; wrong = [i for i in range(len(multi['options'])) if i not in multi['multiAnswers']][:1] + multi['multiAnswers'][:1]
    r = cl.popular(multi, [wrong, wrong[::-1], multi['multiAnswers']])
    assert r['miss'] and r['miss']['pct'] == 67 and cl.popular(multi, [])['popular'] is None


def test_a_majority_of_respondents_is_not_called_a_majority_of_the_room():
    fc = cl.CHALLENGES['civic-wallet-experts'] if cl.CHALLENGES['civic-wallet-experts']['format'] == 'forecast' else next(c for c in cl.CHALLENGES.values() if c['format'] == 'forecast')
    bad = 0 if fc['forecast']['truth'] else 100
    m = cl.popular(fc, [bad, bad], 30)['miss']
    assert ''.join(t for _, t in m['parts']).startswith('100% of the 2 who answered ')
    assert ''.join(t for _, t in cl.popular(fc, [bad, bad], 2)['miss']['parts']).startswith('100% of this room ')


# ---- Moral Machine segment: unscored class polls (council synthesis, 19 Dec 2026) ----

def test_class_polls_are_unscored_and_compare_before_and_after(store):
    m1, m2 = cl.CHALLENGES['mm-class-dilemma-poll'], cl.CHALLENGES['mm-class-dilemma-ai-poll']
    assert m1['format'] == m2['format'] == 'poll' and m2['compare'] == m1['id'] and m1['options'] == m2['options']
    assert cl.scoring.valid(m1, 0) and cl.scoring.valid(m1, 1) and not cl.scoring.valid(m1, 2) and not cl.scoring.valid(m1, [0]) and not cl.scoring.valid(m1, True)
    assert cl.scoring.score(m1, 0) == {'score': 0.0, 'correct': False, 'unscored': True}
    s = store.create(preset='cambridge-emba-2027'); code, key = s['code'], s['secret']
    toks = [store.join(code, f'P{i}')['token'] for i in range(5)]
    c = pick('choice'); store.control(code, key, 'open', c['id'])
    for t in toks: store.submit(code, t, c['answer'])
    store.control(code, key, 'reveal')
    store.control(code, key, 'open', m1['id'])
    for t, a in zip(toks, [0, 0, 0, 1, 1]): store.submit(code, t, a)
    store.control(code, key, 'reveal'); agg = store.state(code)['aggregate']
    assert agg['counts'] == [3, 2] and agg['meanScore'] is None and agg['shareCorrect'] is None and 'compare' not in agg
    store.control(code, key, 'open', m2['id'])
    for t, a in zip(toks[:4], [1, 0, 0, 1]): store.submit(code, t, a)   # one person skips the second poll
    store.control(code, key, 'reveal'); agg = store.state(code)['aggregate']
    assert agg['counts'] == [2, 2] and agg['compare'] == {'id': m1['id'], 'n': 5, 'counts': [3, 2], 'both': 4, 'moved': 1, 'bothBefore': [3, 1], 'bothAfter': [2, 2], 'towards': 0, 'target': m1['options'][0]}   # the message names option 0 (stay in lane, hit one): nobody moved to it here
    store.control(code, key, 'results'); sb = store.state(code, admin=True)['scoreboard']
    assert sb['shift'] == {'both': 4, 'moved': 1, 'towards': 0}   # the closing screen's one line comes from the same before-and-after aggregate
    assert [d['id'] for d in sb['decisions']] == [c['id']] and sb['n_decisions'] == 1   # polls never enter the room's results
    assert all(p['answered'] == 1 and p['average'] == 100 for p in sb['top']) and sb['biggestMiss'] == c['id']
    pub = cl.public_challenge(m2)
    assert pub['classOnly'] is True and pub['compare'] == m1['id'] and 'answerTitle' not in pub
    assert 'P001' in store.export_csv(code, key) and 'Stay in lane' in store.export_csv(code, key)


# ---- council loop 1: one plain scale, rank start order, the widest gap ----

def test_every_score_is_between_zero_and_one_hundred():
    """Forecasts and point splits are clamped at 0, so no screen ever shows a negative score."""
    from server import scoring
    for c in cl.CHALLENGES.values():
        f = c['format']
        if f == 'poll': continue
        n = len(c.get('options') or [])
        tries = {'choice': range(n), 'causal': range(n), 'multi': [[0, 1], [n - 2, n - 1]], 'estimate': [c.get('estimate', {}).get('min'), c.get('estimate', {}).get('max')],
                 'forecast': [0, 25, 50, 75, 100], 'rank': [list(range(n)), list(reversed(range(n)))],
                 'allocate': [[c['allocate']['total'] if i == k else 0 for i in range(n)] for k in range(n)] if f == 'allocate' else [],
                 'delegate': [[0] * len(c['delegate']['tasks']), [len(c['delegate']['choices']) - 1] * len(c['delegate']['tasks'])] if f == 'delegate' else []}[f]
        for r in tries: assert 0 <= scoring.score(c, r)['score'] <= 1, (c['id'], r)

def test_forecast_score_is_fifty_at_fifty_and_zero_when_surely_wrong():
    from server import scoring
    for truth in (True, False):
        c = {'format': 'forecast', 'forecast': {'truth': truth}}
        assert scoring.score(c, 50)['score'] == 0.5
        assert scoring.score(c, 0 if truth else 100)['score'] == 0.0 and scoring.score(c, 100 if truth else 0)['score'] == 1.0
        assert scoring.score(c, 10 if truth else 90)['score'] == 0.0   # a confident wrong call earns 0 (the rule is clamped)
        assert 0 < scoring.score(c, 60 if truth else 40)['score'] < 1

def test_a_ranking_opens_on_an_order_that_is_not_the_study_order():
    """Council loop 1, blocking: the room's phones and the projected list start on the server's order, which is never the answer."""
    from server import scoring
    ranks = [c for c in cl.CHALLENGES.values() if c['format'] == 'rank']
    assert ranks
    for c in ranks:
        p = cl.public_challenge(c); o = p['rankStart']
        assert sorted(o) == list(range(len(c['options']))) and scoring.score(c, o)['score'] < 1 and o != c['rankAnswer'], c['id']
        assert cl.public_challenge(c)['rankStart'] == o   # fixed per decision, so every screen shows the same list
        assert 'rankAnswer' not in p and 'rankTies' not in p

def _one_swaps(o):
    for i in range(len(o) - 1):
        x = list(o); x[i], x[i + 1] = x[i + 1], x[i]; yield x

def test_a_room_that_each_moved_one_arrow_has_no_consensus_on_the_wallets():
    """Loop 9: the lock needs one move, so five laptops each pressing one arrow once must not read as '100% put X first' on the results or the reveal."""
    rank = cl.CHALLENGES['civic-wallet-rank']; start = cl.rank_start(rank)
    lazy = list(_one_swaps(start)); assert lazy and all(cl.rank_is_lazy(o, start) for o in lazy) and cl.rank_is_lazy(start, start)
    r = cl.popular(rank, [lazy[0]] * 5)
    assert r['popular'] is None and r['miss'] is None and r['gap'] is None
    r = cl.popular(rank, [lazy[0], lazy[-1], lazy[0], lazy[-1], start])
    assert r['popular'] is None and r['miss'] is None
    far = next(o for o in __import__('itertools').permutations(range(3)) if list(o) != start and not cl.rank_is_lazy(list(o), start) and list(o)[0] != rank['rankAnswer'][0])
    r = cl.popular(rank, [list(far)] * 3 + lazy)   # a real move still counts, and the lazy ones do not dilute what it says about the people who moved
    assert r['popular'] and r['popular']['text'] == rank['options'][far[0]]

def test_the_reveal_average_counts_every_answer_and_says_how_many_moved(store):
    """Loop 10: the header counts N answers, so the average place counts the same N. Lazy answers are counted apart, never dropped silently."""
    rank = cl.CHALLENGES['civic-wallet-rank']; start = cl.rank_start(rank); lazy = next(_one_swaps(start)); far = list(rank['rankAnswer'])
    assert not cl.rank_is_lazy(far, start)
    s = store.create('x', ''); code, key = s['code'], s['secret']
    toks = [store.join(code)['token'] for _ in range(3)]; store.control(code, key, 'open', rank['id'])
    for t in toks: store.submit(code, t, lazy)
    a = store.aggregate(code, rank['id'])
    assert a['n'] == 3 and a['nMoved'] == 0 and a['meanPosition'] == [round(sum(o.index(i) + 1 for o in [lazy] * 3) / 3, 2) for i in range(3)]   # all answers, so no row is empty beside "3 answers"
    s2 = store.create('y', ''); c2, k2 = s2['code'], s2['secret']; t2 = [store.join(c2)['token'] for _ in range(3)]; store.control(c2, k2, 'open', rank['id'])
    for t, o in zip(t2, (far, lazy, lazy)): store.submit(c2, t, o)
    a = store.aggregate(c2, rank['id']); assert a['n'] == 3 and a['nMoved'] == 1
    want = [round(sum(o.index(i) + 1 for o in [far, lazy, lazy]) / 3, 2) for i in range(3)]; assert a['meanPosition'] == want

def test_no_rank_reveal_names_the_rooms_first_place():
    """Loop 10 (GOALS): the reveal never says what the room put first, on the phone, the laptop or the projector."""
    for f in ('src/app.js', 'src/classroom.js'):
        src = __import__('pathlib').Path(__file__).resolve().parents[1].joinpath(f).read_text(encoding='utf-8')
        assert 'The room put <strong>' not in src and 'function firstLine' not in src, f
        assert 'movedLine' not in src and 'close to the starting order' not in src, f   # loop 14: the starting-order line is gone from every screen

def test_a_ranking_never_opens_on_a_hint_nor_one_swap_from_full_marks():
    """Loop 9: the projected list in the start order must not be ascending or descending in the measured value, and the one move the lock demands cannot give 100."""
    from server import scoring
    for c in (c for c in cl.CHALLENGES.values() if c['format'] == 'rank'):
        o = cl.rank_start(c); sc = scoring.score(c, o)['score']
        assert 0 < sc < 1, (c['id'], o)
        assert all(scoring.score(c, x)['score'] < 1 for x in _one_swaps(o)), (c['id'], o)
        assert o != list(reversed(c['rankAnswer'])), (c['id'], o)
    w = cl.CHALLENGES['civic-wallet-rank']; money = [94.15, 0, 13.45]
    shown = [money[i] for i in cl.rank_start(w)]
    assert shown != sorted(shown) and shown != sorted(shown, reverse=True)

def test_widest_gap_when_no_majority_is_wrong(store):
    """Council loop 1: with no majority on one wrong answer the results screen still names the widest gap between the room's most common answer and the study."""
    ch = cl.CHALLENGES['dimant-deviant-choice']; w = [i for i in range(len(ch['options'])) if i != ch['answer']]
    r = cl.popular(ch, [w[0], w[0], ch['answer'], w[1], ch['answer']])   # 40% on one wrong option, 40% right
    assert r['gap'] is None and r['miss'] is None   # a tie with the right answer is not a gap
    r = cl.popular(ch, [w[0], w[0], w[0], ch['answer'], w[1], ch['answer'], w[1]])   # 3 of 7 wrong together, 2 right
    assert r['miss'] is None and r['gap'] and r['gap']['pct'] == 43 and ch['options'][w[0]] in ''.join(t for _, t in r['gap']['parts'])
    r = cl.popular(ch, [w[0]] * 4 + [ch['answer']] * 3)
    assert r['miss'] and r['miss'] is r['gap']
    s = store.create('x', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
    ps = [store.join(code) for _ in range(7)]
    store.control(code, key, 'open', ch['id'])
    for p, a in zip(ps, [w[0], w[0], w[0], ch['answer'], w[1], ch['answer'], w[1]]): store.submit(code, p['token'], a)
    store.control(code, key, 'reveal')
    sb = store.control(code, key, 'results')['scoreboard']
    assert sb['misses'] == [] and sb['gaps'] == [ch['id']]


def test_message_direction_counts_only_those_who_moved_towards_the_named_option(store):
    """Loop 4: the before-and-after reveal says how many of those who changed moved towards the message, only because the bank names that option."""
    m1, m2 = cl.CHALLENGES['mm-class-dilemma-poll'], cl.CHALLENGES['mm-class-dilemma-ai-poll']
    assert m2['messageTowards'] == 0 and m2['message'] in m2['scene'] + ' ' + m2['message'] and 'message' in cl.public_challenge(m2) and 'messageTowards' not in cl.public_challenge(m2)
    s = store.create(preset='cambridge-emba-2027'); code, key = s['code'], s['secret']
    toks = [store.join(code)['token'] for _ in range(5)]
    store.control(code, key, 'open', m1['id'])
    for t, a in zip(toks, [1, 1, 1, 0, 0]): store.submit(code, t, a)
    store.control(code, key, 'open', m2['id'])
    for t, a in zip(toks, [0, 0, 1, 1, 0]): store.submit(code, t, a)   # two move to option 0, one moves away, two keep
    store.control(code, key, 'reveal'); cmp = store.state(code)['aggregate']['compare']
    assert (cmp['both'], cmp['moved'], cmp['towards']) == (5, 3, 2)


def test_a_participants_own_average_is_the_integer_on_the_projector(store):
    """Loop 4, blocking: the phone and the projector's top three show one integer, computed once from the raw total and rounded half up (12.5 is 13, not Python's 12)."""
    assert cl.half_up(12.5) == 13 and cl.half_up(32.5) == 33 and cl.half_up(32.499) == 32 and cl.half_up(0.5) == 1 and cl.half_up(99.5) == 100
    s = store.create(); code, key = s['code'], s['secret']
    a, b = store.join(code), store.join(code)
    choices = [c for c in cl.CHALLENGES.values() if c['format'] == 'choice'][:8]
    for k, c in enumerate(choices):
        store.control(code, key, 'open', c['id'])
        right, wrong = c['answer'], (c['answer'] + 1) % len(c['options'])
        store.submit(code, a['token'], right if k == 0 else wrong)   # 1 of 8 right: 12.5
        store.submit(code, b['token'], right)
        store.control(code, key, 'reveal')
    store.control(code, key, 'results'); sb = store.state(code, admin=True)['scoreboard']
    top = {p['number']: p['average'] for p in sb['top']}
    mine_a, mine_b = store.mine(code, a['token']), store.mine(code, b['token'])
    assert top[a['number']] == mine_a['average'] == 13 and top[b['number']] == mine_b['average'] == 100
    assert (mine_a['answered'], mine_a['matched']) == (8, 1)
    with pytest.raises(cl.Forbidden): store.mine(code, 'not-a-token')


def test_reveal_figures_round_half_up_not_to_even(store):
    """Loop 5: 1 of 8 matched is 13 per cent (12.5 rounds up), 3 of 8 is 38 (37.5), never Python's banker's 12 and 38 beside each other."""
    s = store.create('x'); code, key = s['code'], s['secret']; c = pick('choice')
    for want, k in ((13, 1), (38, 3)):
        s = store.create('x'); code, key = s['code'], s['secret']; store.control(code, key, 'open', c['id'])
        wrong = next(i for i in range(len(c['options'])) if i != c['answer'])
        for i in range(8): store.submit(code, store.join(code)['token'], c['answer'] if i < k else wrong, None)
        store.control(code, key, 'reveal'); agg = store.state(code)['aggregate']
        assert agg['shareCorrect'] == want and agg['meanScore'] == want, (k, agg['shareCorrect'], agg['meanScore'])


def test_the_closing_question_is_unscored_and_repeats_the_four_questions_of_the_slides(store):
    c = cl.CHALLENGES['own-fix-poll']; assert c['own'] and c['format'] == 'poll' and len(c['options']) == 4 and cl.PRESETS['cambridge-emba-2027']['show'][-3:] == ['p16', 'own-fix-poll', 'p17']
    s = store.create('x', 'cambridge-emba-2027'); code, key = s['code'], s['secret']; toks = [store.join(code)['token'] for _ in range(3)]
    d = cl.CHALLENGES['bz08']; store.control(code, key, 'open', 'bz08'); [store.submit(code, t, 90) for t in toks]; store.control(code, key, 'reveal'); store.control(code, key, 'results')
    before = store.scoreboard(code)
    store.control(code, key, 'open', 'own-fix-poll'); [store.submit(code, t, a) for t, a in zip(toks, (0, 3, 3))]; store.control(code, key, 'reveal')   # it opens after the results
    assert store.aggregate(code, 'own-fix-poll')['counts'] == [1, 0, 0, 2]
    after = store.scoreboard(code); assert after['n_decisions'] == before['n_decisions'] and [x['id'] for x in after['decisions']] == ['bz08']


def test_own_words_and_names_reach_the_presenter_alone(store):
    s = store.create('x', 'cambridge-emba-2027'); code, key = s['code'], s['secret']; toks = [store.join(code, n)['token'] for n in ('Amara', 'Ben', '')]
    store.control(code, key, 'open', 'bz08'); [store.submit(code, t, a, note='not asked for') for t, a in zip(toks, (100, 0, 100))]
    assert store.state(code, True)['voices'] == []   # nobody is named while a question is open
    store.control(code, key, 'reveal'); right = store.state(code, True)['voices']; assert len(right) == 1 and right[0]['name'] in ('Amara', 'Ben') and set(right[0]) == {'number', 'name'}
    store.control(code, key, 'open', 'own-fix-poll'); store.submit(code, toks[0], 3, note='  Late   fee for expenses <b>' + 'x' * 60); store.submit(code, toks[1], 0)
    v = store.state(code, True)['voices']; assert [(x['name'], x['answer'], bool(x['note'])) for x in v] == [('Amara', 3, True), ('Ben', 0, False)] and len(v[0]['note']) <= cl.NOTE_MAX + 1 and v[0]['note'].startswith('Late fee for expenses')
    assert 'voices' not in store.state(code) and 'Late fee' not in json.dumps(store.state(code)) and store.my_note(code, toks[0], 'own-fix-poll') == v[0]['note'] and store.my_note(code, toks[1], 'own-fix-poll') == ''
    csv = store.export_csv(code, key); assert csv.splitlines()[0].endswith(',note') and csv.count('Late fee') == 1 and 'not asked for' not in csv
    store.control(code, key, 'end'); assert not store.db().execute('SELECT * FROM notes').fetchall()
