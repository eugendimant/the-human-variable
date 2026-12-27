"""The one-window show (/show): the slides and the class in one full-screen window, moved by one clicker, served to the presenter's own laptop alone.
The real slides are not part of the repository, so a tiny stand-in deck with the same functions is used."""
import base64, json, re, subprocess, sys, threading, time, urllib.error, urllib.request
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import start_cambridge as L
from server import app, classroom as cl

PRE = 'cambridge-emba-2027'
DECK = """<!doctype html><title>deck</title><h1 id=t></h1><script>
const P = Array.from({ length: 27 }, (_, i) => i), starts = [1,2,4,5,7,8,9,10,11,12,13,15,16,17,20,21,22,23,24,25,26]; let i = 0;
const go = n => { i = n; t.textContent = 'slide ' + (n + 1) }; go(0);
window.live = { go, P, starts, play() { }, rest() { }, busy: () => false, asked: [{ q: 'Is <b>two</b> right?', a: 'Two is right.', at: ['p2'] }, { q: 'And sixteen?', a: 'Sixteen too.', at: ['p16'] }], get i() { return i } };</script>"""


@pytest.fixture()
def show(tmp_path, monkeypatch):
    deck = tmp_path / 'x_live.html'; deck.write_text(DECK, encoding='utf-8')
    monkeypatch.setattr(app, 'SHOW_DECK', str(deck)); app.STORE = S = cl.Store(tmp_path / 's.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield S, f'http://127.0.0.1:{srv.server_address[1]}'
    srv.shutdown()


def status(url, **headers):
    try: return urllib.request.urlopen(urllib.request.Request(url, headers=headers)).status
    except urllib.error.HTTPError as e: return e.code


def test_the_show_and_the_slides_stay_on_the_presenters_laptop(show, monkeypatch):
    _, base = show
    for path in ('/show', '/show/deck', '/show/desk'):
        assert status(base + path) == 200
        for h in ({'Host': 'brave-lemon.trycloudflare.com'}, {'CF-Connecting-IP': '1.2.3.4'}, {'X-Forwarded-For': '1.2.3.4'}, {'Host': '192.168.1.4:8000'}): assert status(base + path, **h) == 404, (path, h)
    monkeypatch.setattr(app, 'SHOW_DECK', '')
    assert status(base + '/show') == 404 and status(base + '/show/deck') == 404 and status(base + '/show/desk') == 404
    assert not [p for p in subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True).stdout.split('\n') if p.endswith(('_live.html', '.pdf', '.tex'))]


def test_the_running_order_plays_every_decision_once_and_both_orders_agree():
    a, b = (next(p for p in cl.BANK['presets'] if p['id'] == i) for i in (PRE, PRE + '-b'))
    for p in (a, b):
        assert [x for x in p['show'] if x in cl.CHALLENGES] == p['ids'] and [x for x in p['show'] if re.fullmatch(r'p\d+', x)] == [f'p{n}' for n in range(1, 18) if n != 5]
        assert set(p['show']) - set(p['ids']) - {f'p{n}' for n in range(1, 18)} == {'join', 'results'}
    assert [(x, y) for x, y in zip(a['show'], b['show']) if x != y] == [('bz08', 'dimant-requiem-forecast')]


def test_the_launcher_opens_the_show_when_the_slides_are_there_and_the_console_otherwise(tmp_path, monkeypatch):
    game = tmp_path / 'game'; (game / 'slides').mkdir(parents=True); s = {'code': 'AB2CD', 'secret': 'k' * 32, 'title': 'x', 'preset': PRE}; pub = 'https://a-b.trycloudflare.com'
    assert L.find_deck(game) is None
    old, new = game / 'slides' / 'S_v1_live.html', game / 'slides' / 'S_v2_live.html'; old.write_text('1'); new.write_text('2'); import os; os.utime(old, (1, 1))
    assert L.find_deck(game) == new
    monkeypatch.setattr(L, 'find_deck', lambda *a: new); link = L.class_link(pub, 8123, s); assert link.startswith('http://127.0.0.1:8123/show#launch=')
    blob = link.split('#launch=')[1]; assert json.loads(base64.urlsafe_b64decode(blob + '=' * (-len(blob) % 4))) == {**s, 'public': pub}
    assert L.server_env('p', 1, tmp_path)['THV_SHOW_DECK'] == str(new) and 'press F' not in ' '.join(L.ready_lines('1', False)) and 'fills the projector' in L.ready_lines('1', True)[0]
    monkeypatch.setattr(L, 'find_deck', lambda *a: None); assert L.class_link(pub, 8123, s) == L.console_link(pub, s)


@pytest.fixture(scope='module')
def browser():
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p:
        try: b = p.chromium.launch()
        except Exception as e: pytest.skip(f'no browser: {e}')
        yield b; b.close()


class Stage:
    def __init__(self, browser, S, base, n=5):
        self.S, self.base = S, base; self.s = S.create('Cambridge Judge EMBA', PRE); self.toks = [S.join(self.s['code'])['token'] for _ in range(n)]
        self.ctx = browser.new_context(viewport={'width': 1280, 'height': 720}); self.errors = []; self.pg = self.open(self.ctx)
    def open(self, ctx):
        pg = ctx.new_page(); pg.on('pageerror', lambda e: self.errors.append(str(e))); blob = base64.urlsafe_b64encode(json.dumps({**self.s, 'public': 'https://a-b.trycloudflare.com'}).encode()).decode().rstrip('=')
        pg.goto(self.base + '/show#launch=' + blob); pg.wait_for_function('() => window.show', timeout=20000); return pg
    def step(self, pg=None): return (pg or self.pg).evaluate('show.steps[show.at]')
    def name(self, pg=None): return self.step(pg)['name']
    def answer(self):
        st = self.step(); f = cl.CHALLENGES[st['id']]['format'] if st['kind'] == 'open' else ''
        for t in self.toks if f else (): self.S.submit(self.s['code'], t, {'rank': [1, 2, 0], 'multi': [0, 1], 'choice': 1, 'poll': 0}.get(f, 40), 50 if cl.CHALLENGES[st['id']].get('mirror') else None, st['id'])
    def forward(self, twice=False):
        i = self.pg.evaluate('show.at'); t = time.time()
        while self.pg.evaluate('show.at') == i and time.time() - t < 9:
            self.pg.keyboard.press('PageDown')
            if twice: self.pg.wait_for_timeout(100); self.pg.keyboard.press('PageDown')
            self.pg.wait_for_timeout(150)
        return self.pg.evaluate('show.at') - i
    def until(self, name):
        for _ in range(60):
            if self.name() == name: return
            self.answer(); assert self.forward() == 1, self.name()
        raise AssertionError(name)
    def keys(self, *k):
        for x in k: self.pg.keyboard.press(x)
        self.pg.wait_for_timeout(700)


def test_forward_alone_plays_the_whole_session_and_a_double_press_skips_nothing(show, browser):
    st = Stage(browser, *show); n = st.pg.evaluate('show.steps.length'); seen = [st.name()]
    while st.pg.evaluate('show.at') < n - 1:
        st.answer(); assert st.forward(twice=True) == 1, st.name(); seen.append(st.name())
        if len(seen) == 15: st.pg.reload(); st.pg.wait_for_function('() => window.show', timeout=20000); assert st.name() == seen[-1]   # a reload stays where it was
    assert seen[0] == 'Page 1' and seen[-1] == 'Page 17' and 'Join screen' in seen, seen
    r = st.S.state(st.s['code'], admin=True); assert sorted(r['revealed']) == sorted(set(cl.PRESETS[PRE]['ids']) - {'mm-class-dilemma-poll'}) and not st.errors, st.errors


def test_jumps_back_a_backup_page_a_second_window_and_the_spare_decision(show, browser):
    st = Stage(browser, *show); d3 = 'Seeing peers’ choices'; st.until(d3)
    st.keys('1', '8', 'Enter'); assert st.pg.evaluate("document.querySelector('#deck').classList.contains('on')") and st.name() == d3
    st.keys('PageDown'); assert st.pg.evaluate("document.querySelector('#game').classList.contains('on')") and st.name() == d3   # the backup page hands back to the open decision
    st.keys('1', '2', 'Enter'); assert st.name() == d3 and 'Reveal the open decision first' in st.pg.text_content('#note')
    st.until(d3 + ', result'); st.pg.wait_for_timeout(2300); st.keys('PageUp'); assert st.name() == 'Page 6'   # back never reopens a decision
    st.keys('PageDown'); assert st.name() == d3 + ', result' and st.S.state(st.s['code'], admin=True)['phase'] == 'revealed'
    other = browser.new_context(viewport={'width': 1280, 'height': 720}); pg = st.open(other); assert st.name(pg) == d3 + ', result'; other.close()   # another browser opens where the class is
    st.pg.wait_for_timeout(1800); st.keys('1', '2', 'Enter'); assert st.name() == d3 + ', result'; st.keys('1', '2', 'Enter'); assert st.name() == 'Page 12'; st.keys('s'); assert 'Four honesty messages' in st.pg.text_content('#note')
    st.forward(); assert st.step()['id'] == 'dimant-requiem-forecast' and st.S.state(st.s['code'], admin=True)['challenge'] == 'dimant-requiem-forecast'
    assert 'Decision 7 of 8' in st.pg.frame_locator('#game').locator('.stage-kick').text_content()
    st.keys('s'); assert 'already seen' in st.pg.text_content('#note') and st.step()['id'] == 'dimant-requiem-forecast'
    st.keys('t'); assert 'Page 12' in st.pg.text_content('#times') and not st.errors, st.errors


def test_s_on_the_first_two_pages_changes_the_opening_story_and_a_reload_keeps_it(show, browser):
    st = Stage(browser, *show); page = lambda: st.pg.evaluate('show.steps[show.at].page'); up = lambda: st.pg.evaluate("document.querySelector('#deck').contentWindow.live.i")
    st.keys('s'); assert st.name() == 'Page 1' and 'letter about saving' in st.pg.text_content('#note')
    st.forward(); assert page() == 21 and up() == st.pg.evaluate("document.querySelector('#deck').contentWindow.live.starts[20]") - 1
    st.pg.reload(); st.pg.wait_for_function('() => window.show', timeout=20000); assert page() == 21
    st.keys('s'); assert page() == 2 and 'sign in the park' in st.pg.text_content('#note'); st.keys('s'); assert page() == 21
    st.until('Page 3'); st.keys('s'); assert page() == 3 and 'Four honesty messages' in st.pg.text_content('#note') and not st.errors, st.errors   # from page 3 on the same key belongs to decision 7


def test_a_backup_page_plays_its_own_clicks_and_s_works_from_it(show, browser):
    st = Stage(browser, *show); up = lambda: st.pg.evaluate("document.querySelector('#deck').contentWindow.live.i + 1"); step = lambda: (st.keys('PageDown'), up())[1]
    st.until('Page 3'); st.keys('2', '1', 'Enter'); assert up() == 26 and step() == 27 and step() == 4 and st.name() == 'Page 3'   # both clicks of page 21, then back
    st.keys('1', 'Enter'); st.keys('2', '1', 'Enter'); st.keys('s'); assert up() == 1 and st.name() == 'Page 1' and st.pg.evaluate('show.steps[1].page') == 21 and not st.errors, st.errors


def test_messages_for_the_presenter_go_to_the_private_screen_and_the_first_press_turns_the_dots(show, browser):
    st = Stage(browser, *show); st.until('Page 3')
    with st.pg.expect_popup() as pop: st.pg.keyboard.press('m')
    d = pop.value; d.wait_for_function('() => document.querySelector("#keys").textContent.includes("swap decision 7")'); st.keys('s')
    assert 'Four honesty messages' in d.text_content('#skip') and st.pg.is_hidden('#note') and 'day-care question back' in d.text_content('#keys'); st.keys('s')
    for name, vals in (('What the experts expected', (90, 90, 95, 10, 10)), ('Fines for late parents', (90, 85, 80, 100, 10))):
        st.until(name)
        for t, v in zip(st.toks, vals): st.S.submit(st.s['code'], t, v, None, st.step()['id'])
        st.forward()
    st.until('Results'); G = st.pg.frame_locator('#game'); shade = lambda: G.locator('.sure-w').first.evaluate('e => getComputedStyle(e).fill')
    assert shade() == 'rgb(255, 255, 255)'; st.pg.wait_for_timeout(2300); st.pg.keyboard.press('PageDown'); st.pg.wait_for_timeout(1100)
    assert st.name() == 'Results' and shade() == 'rgb(240, 104, 92)'; st.pg.wait_for_timeout(1000); assert st.forward() == 1 and st.name() == 'Results, top three' and not st.errors, st.errors


def test_a_dot_in_the_corner_says_that_the_session_runs_late(show, browser):
    for i in (PRE, PRE + '-b'): x = cl.PRESETS[i]; assert x['spare'] == ['p9', 'p10', 'p15'] and len(x['clock']) == len(x['show']) and x['clock'] == sorted(x['clock']) and x['clock'][-1] < 90
    st = Stage(browser, *show); st.until('Page 3'); assert st.pg.locator('#late').is_hidden()
    st.pg.evaluate('show.log[1].t -= 6 * 60000'); st.forward(); assert st.pg.locator('#late').is_visible()   # page 4 belongs to minute 5 and minute 7 has begun
    st.pg.evaluate('show.log[1].t += 6 * 60000'); st.forward(); assert st.pg.locator('#late').is_hidden() and not st.errors, st.errors


def test_the_private_screen_mirrors_the_room_moves_the_show_and_skips_a_page_when_late(show, browser):
    st = Stage(browser, *show); st.until('Page 4'); st.forward()
    with st.pg.expect_popup() as pop: st.pg.keyboard.press('m')
    d = pop.value; d.on('pageerror', lambda e: st.errors.append(str(e))); d.set_viewport_size({'width': 1536, 'height': 730}); d.wait_for_timeout(900)
    assert d.text_content('#n1') == 'Page 4' and d.text_content('#n2') == 'Join screen' and d.text_content('#clock-s') == 'on time' and d.is_hidden('#skip')
    def go(name):
        for _ in range(200):
            if st.name() == name: return
            st.answer(); d.keyboard.press('PageDown'); d.wait_for_timeout(250)   # the clicker lands in whichever window is in front
        raise AssertionError(name)
    d3 = 'Seeing peers’ choices'; go(d3); st.answer(); d.wait_for_function("() => document.querySelector('#ans b').textContent === '5 of 5'", timeout=9000)
    assert 'If people who saw nothing gave' in d.frame_locator('#g1').locator('body').inner_text() and d.text_content('#card') == 'Seeing peers’ choices cut donations by about 20%'
    go('Page 9'); st.pg.evaluate('show.log[1].t -= 45 * 60000'); d.wait_for_timeout(600); assert d.text_content('#skip') == 'Press K to skip page 10' and st.pg.locator('#late').is_hidden()
    d.keyboard.press('k'); d.wait_for_timeout(400); go('The brakes fail, with a message, result'); d.wait_for_timeout(500); assert d.text_content('#n2') == 'Page 11'
    st.pg.reload(); st.pg.wait_for_function('() => window.show', timeout=20000); d.wait_for_timeout(600); go('Page 11')   # a reload keeps the page out, and the private screen finds the show again
    d.keyboard.press('t'); t = d.inner_text('#times'); assert 'Page 9' in t and 'Page 10' not in t and '45:0' in t and d.locator('#times .over').count() >= 1
    fits = d.evaluate("() => [...document.querySelectorAll('main *')].every(e => { const r = e.getBoundingClientRect(); return e.closest('.box') || !r.width || (r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1) })")
    assert fits and not st.errors, st.errors


def test_a_laptop_keeps_the_findings_beside_its_own_answers(show, browser):
    S, base = show; s = S.create('Cambridge Judge EMBA', PRE); code, key = s['code'], s['secret']; ph = browser.new_page(viewport={'width': 1366, 'height': 641}); errs = []; ph.on('pageerror', lambda e: errs.append(str(e)))
    ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait')
    for cid, js in (('misperceived-norms-support', "const e=document.querySelector('#est');e.value=35;e.dispatchEvent(new Event('input',{bubbles:true}))"), ('bz08', '')):
        S.control(code, key, 'open', cid); ph.wait_for_selector('#lock-btn', timeout=9000); ph.evaluate(js) if cid != 'bz08' else (ph.keyboard.press('1'), ph.evaluate("const e=document.querySelector('#fc');e.value=80;e.dispatchEvent(new Event('input',{bubbles:true}))"))
        ph.wait_for_timeout(150); ph.click('#lock-btn'); ph.wait_for_timeout(900); S.control(code, key, 'reveal'); ph.wait_for_selector('.reveal-title', timeout=9000)
    S.control(code, key, 'results'); ph.wait_for_selector('.rm-found', timeout=9000); t = ph.inner_text('.rm-found')
    assert '87% of the men agreed' in t and 'You said: 35%.' in t and 'You said true: “Once the fine ended' in t and 'Score' not in t, t
    S.control(code, key, 'open', 'own-fix-poll'); ph.wait_for_selector('#lock-btn', timeout=9000); ph.keyboard.press('2'); ph.click('#lock-btn'); ph.wait_for_timeout(900); S.control(code, key, 'reveal')
    with ph.expect_download(timeout=9000) as d: ph.click('[data-act=save-class]')
    h = Path(d.value.path()).read_text(encoding='utf-8'); assert d.value.suggested_filename.endswith('.html') and 'Could people push back?' in h and 'You said: 35%.' in h and 'https://doi.org/' in h and code not in h and not errs, errs
    ph.close()


def test_the_closing_question_shows_the_rooms_own_fixes_and_h_hides_them(show, browser):
    st = Stage(browser, *show); S, code = st.S, st.s['code']; words = ['Late fee for expenses', 'Badge check at every door', '', 'League table', '<b>Parking fine</b>']
    st.keys('1', '6', 'Enter'); st.keys('1', '6', 'Enter'); st.forward(); assert st.name() == 'Your own fix'
    with st.pg.expect_popup() as pop: st.pg.keyboard.press('m')
    d = pop.value; d.set_viewport_size({'width': 1536, 'height': 730})
    for t, a, w in zip(st.toks, (3, 2, 1, 0, 3), words): S.submit(code, t, a, None, 'own-fix-poll', w)
    G = st.pg.frame_locator('#game'); rv = G.locator('.own-rv')
    d.wait_for_function("() => document.querySelector('#fixes').innerText.includes('Badge check')", timeout=9000); assert 'Badge check' not in G.locator('body').inner_text()   # the presenter reads them first
    st.forward(); G.locator('.own-rv.named').wait_for(timeout=9000); t = rv.inner_text(); assert all(w in t for w in words)   # typed markup stays plain text
    st.keys('h'); t = rv.inner_text(); assert 'Late fee' not in t and 'late parents' in t
    st.keys('h'); assert 'Late fee' in rv.inner_text() and not st.errors, st.errors


def test_a_laptop_changes_over_to_the_second_address_in_the_middle_of_a_question(show, browser, monkeypatch):
    S, base = show; A, B = 'https://one-a.trycloudflare.com', 'https://two-b.trycloudflare.com'; dead = set()
    monkeypatch.setattr(app, 'LINKS', {'all': [A, B], 'short': '', 'public': A, 'v': 1}); monkeypatch.setattr(app, 'CSP', app.CSP.replace("connect-src 'self'", "connect-src 'self' https://*.trycloudflare.com"))
    s = S.create('x', PRE); ctx = browser.new_context(viewport={'width': 1536, 'height': 730}); errors = []
    def route(r):
        h = r.request.url.split('/')[2]
        return r.abort() if h in dead else r.fulfill(response=r.fetch(url=r.request.url.replace('https://' + h, base)))
    ctx.route('https://*.trycloudflare.com/**', route); pg = ctx.new_page(); pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.goto(f'{A}/?room={s["code"]}&edition=cambridge'); pg.wait_for_selector('#room-name-in'); S.control(s['code'], s['secret'], 'open', 'misperceived-norms-support'); pg.wait_for_selector('#lock-btn')
    dead.add(A[8:]); pg.locator('input[type=range]').first.fill('40'); pg.click('#lock-btn')
    for _ in range(80):
        if S.state(s['code'], True)['responses']: break
        pg.wait_for_timeout(250)
    assert S.state(s['code'], True)['responses'] == 1
    S.control(s['code'], s['secret'], 'reveal'); pg.wait_for_selector('.lap-rv', timeout=15000); ctx.close(); assert not errors, errors


def test_the_room_guesses_itself_and_sees_the_gap(show, browser):
    st = Stage(browser, *show); S, code, key = st.S, st.s['code'], st.s['secret']; ph = browser.new_page(viewport={'width': 1366, 'height': 641}); ph.on('pageerror', lambda e: st.errors.append(str(e)))
    ph.goto(show[1] + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait'); st.keys('8', 'Enter'); st.keys('8', 'Enter'); st.forward(); assert st.step()['id'] == 'room-mirror-poll'
    G = st.pg.frame_locator('#game'); G.locator('.mir-ask').wait_for(timeout=9000); assert 'What share of this room says yes?' in G.locator('.mir-ask').inner_text()
    ph.wait_for_selector('#guess', timeout=9000); ph.keyboard.press('1'); ph.wait_for_timeout(150); assert ph.locator('#lock-btn').is_disabled()   # half an answer is not an answer
    ph.evaluate("const e=document.querySelector('#guess');e.value=35;e.dispatchEvent(new Event('input',{bubbles:true}))"); ph.click('#lock-btn'); ph.wait_for_timeout(700)
    with pytest.raises(cl.ClassroomError): S.submit(code, st.toks[0], 0, None, 'room-mirror-poll')
    for t, a, g in zip(st.toks, (0, 0, 0, 0, 1), (30, 40, 50, 60, 20)): S.submit(code, t, a, g, 'room-mirror-poll')
    st.forward(); G.locator('.stg').wait_for(timeout=9000); assert '83% of you said yes. You guessed 38%' in G.locator('body').inner_text()   # five of six, and the middle of six guesses
    ph.wait_for_function("() => document.body.innerText.includes('More people said yes than you thought.')", timeout=9000); t = ph.inner_text('body'); assert '35%' in t and '83%' in t
    assert S.state(code, admin=True).get('voices') in (None, []) and S.scoreboard(code)['n_decisions'] == 0 and not st.errors, st.errors   # no names, no score
    h = S.report(code, key); assert '83% said yes. The middle guess was 38%.' in h and code not in h; ph.close()


def test_results_say_how_often_the_room_was_wrong_when_it_felt_sure_and_j_brings_the_address_back(show, browser):
    st = Stage(browser, *show); S, code = st.S, st.s['code']
    st.until('Lost wallets, different contents'); G = st.pg.frame_locator('#game'); assert G.locator('.join-slim').is_visible()
    for name, vals in (('What the experts expected', (90, 90, 95, 10, 10)), ('Fines for late parents', (90, 85, 80, 100, 10))):   # true, then false: three of five and one of five are sure and right
        st.until(name)
        for t, v in zip(st.toks, vals): S.submit(code, t, v, None, st.step()['id'])
        st.forward()
    st.until('Small fine, which message?'); assert G.locator('.join-slim').is_hidden(); st.keys('j'); assert G.locator('.join-slim').is_visible(); st.keys('j'); assert G.locator('.join-slim').is_hidden()
    sb = S.scoreboard(code)['sure']; assert sb['from'] == 80 and sb['n'] >= 10 and 0 < sb['right'] < sb['n'], sb
    st.until('Results'); t = G.locator('.stg').inner_text(); assert 'You were at least 80% sure. How many answers are wrong?' in t and 'you were wrong' not in t, t   # first the question, his press brings the answer
    st.pg.wait_for_timeout(2400); st.pg.keyboard.press('PageDown'); st.pg.wait_for_timeout(1500); assert st.name() == 'Results'; t = G.locator('.stg').inner_text(); assert f"you were wrong {100 - int(100 * sb['right'] / sb['n'] + .5)}% of the time" in t, (t, sb)
    st.pg.reload(); st.pg.wait_for_function('() => window.show', timeout=20000); st.pg.wait_for_timeout(600); assert st.name() == 'Results'   # a reload stays on the picture
    st.forward(); assert st.name() == 'Results, top three' and not st.errors, st.errors


def test_a_reminder_for_the_calendar_carries_the_persons_own_fix(show, browser):
    S, base = show; s = S.create('Cambridge Judge EMBA', PRE); code, key = s['code'], s['secret']; ph = browser.new_page(viewport={'width': 1366, 'height': 641}); errs = []; ph.on('pageerror', lambda e: errs.append(str(e)))
    ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait'); S.control(code, key, 'open', 'own-fix-poll'); ph.wait_for_selector('#own-note', timeout=9000)
    ph.fill('#own-note', 'Late fee; expenses, \\ travel'); ph.click('[data-choice="2"]'); ph.click('#lock-btn'); ph.wait_for_timeout(700); S.control(code, key, 'reveal')
    with ph.expect_download(timeout=9000) as d: ph.click('[data-act=remind-class]')
    raw = Path(d.value.path()).read_bytes(); t = raw.decode('utf-8'); assert d.value.suggested_filename.endswith('.ics') and all(len(l) <= 75 for l in raw.split(b'\r\n')), raw
    u = t.replace('\r\n ', ''); day = (time.strftime('%Y%m%d', time.localtime(time.time() + 28 * 86400))); assert f'DTSTART;VALUE=DATE:{day}' in u and 'Late fee\\; expenses\\, \\\\ travel' in u and 'BEGIN:VALARM' in u and u.rstrip().endswith('END:VCALENDAR') and code not in u and not errs, (u, errs)
    ph.close()


def test_the_own_score_and_the_last_screen_keep_their_margins_at_every_size(show, browser):
    S, base = show; s = S.create('Cambridge Judge EMBA', PRE); code, key = s['code'], s['secret']; ph = browser.new_page(viewport={'width': 1440, 'height': 760}); errs = []; ph.on('pageerror', lambda e: errs.append(str(e)))
    ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait'); sizes = ((390, 780), (820, 700), (1024, 650), (1280, 600), (1440, 760), (1920, 950))
    for cid in [i for i in cl.PRESETS[PRE]['ids'] if cl.CHALLENGES[i]['format'] in ('choice', 'causal', 'poll', 'forecast') and not cl.CHALLENGES[i].get('own')]:
        S.control(code, key, 'open', cid); ph.wait_for_selector('#lock-btn', timeout=9000); ph.wait_for_timeout(150); ph.keyboard.press('1')
        for i, v in (('#fc', 80), ('#guess', 60)): ph.locator(i).count() and ph.eval_on_selector(i, "(e,v)=>{e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}", v)
        ph.wait_for_timeout(120); ph.click('#lock-btn'); ph.wait_for_selector('text=Your answer is in', timeout=9000); S.control(code, key, 'reveal'); ph.wait_for_selector('.reveal-title,.lap-rv', timeout=9000)
    S.control(code, key, 'results'); ph.wait_for_selector('.rm-found', timeout=9000); assert ph.locator('.rm-found li').count() >= 5
    for w, h in sizes:
        ph.set_viewport_size({'width': w, 'height': h}); ph.wait_for_timeout(350)
        top, left, bottom, wide = ph.evaluate("() => { const r = document.querySelector('.rm-found').getBoundingClientRect(); return [r.top + scrollY, r.left, r.bottom + scrollY, document.documentElement.scrollWidth - innerWidth] }")
        assert left >= 12 and wide <= 1 and top >= 12 and (w < 1000 or bottom <= h - 12), (w, h, top, left, bottom, wide)
    S.control(code, key, 'open', 'own-fix-poll'); ph.wait_for_selector('#own-note', timeout=9000); ph.fill('#own-note', 'Late fee'); ph.click('[data-choice="0"]'); ph.click('#lock-btn'); ph.wait_for_timeout(700); S.control(code, key, 'reveal'); ph.wait_for_selector('.own-four', timeout=9000)
    for w, h in sizes:
        ph.set_viewport_size({'width': w, 'height': h}); ph.wait_for_timeout(350)
        y = ph.evaluate("() => ['.lap-own h1', '.own-said', '.own-four', '.own-save'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.top, r.bottom] })")
        assert all(a[1] <= b[0] + 1 for a, b in zip(y, y[1:])) and (w < 1000 or y[-1][1] <= h), (w, h, y)
    assert not errs, errs; ph.close()


def test_q_answers_the_questions_of_the_page_that_is_up_on_the_private_screen_only(show, browser):
    st = Stage(browser, *show); st.keys('2', 'Enter')
    with st.pg.expect_popup() as pop: st.pg.keyboard.press('m')
    d = pop.value; d.set_viewport_size({'width': 1440, 'height': 760}); d.wait_for_function("() => document.querySelector('#n1').textContent === 'Page 2'", timeout=9000); A = d.locator('#asked')
    d.keyboard.press('q'); d.wait_for_timeout(300); assert A.inner_text().split('\n') == ['Is <b>two</b> right?', 'Two is right.'] and 'Two is right' not in st.pg.content()
    d.keyboard.press('q'); d.wait_for_timeout(300); assert 'Two is right.' in A.inner_text() and 'Sixteen too.' in A.inner_text()
    d.keyboard.press('q'); d.wait_for_timeout(300); assert A.is_hidden()
    d.keyboard.press('q'); d.wait_for_timeout(300); assert A.is_visible(); st.pg.wait_for_timeout(600); st.forward(); d.wait_for_timeout(500); assert A.is_hidden() and not st.errors, st.errors   # the next step closes it


def test_a_click_on_a_fix_shows_it_alone_and_forward_returns_to_all_of_them(show, browser):
    st = Stage(browser, *show); S, code = st.S, st.s['code']; long = 'W' * 6 + ' weekly report on expenses abroad'; words = ['Late fee', long, '', '<b>Parking fine</b>', 'League table']
    st.keys('1', '6', 'Enter'); st.keys('1', '6', 'Enter'); st.forward()
    with st.pg.expect_popup() as pop: st.pg.keyboard.press('m')
    d = pop.value; d.set_viewport_size({'width': 1440, 'height': 760})
    for t, a, w in zip(st.toks, (3, 2, 1, 0, 3), words): S.submit(code, t, a, None, 'own-fix-poll', w)
    G = st.pg.frame_locator('#game'); st.forward(); G.locator('.own-rv.named').wait_for(timeout=9000); at = st.pg.evaluate('show.at')
    for w, k in (('Late fee', 4), (long, 3), ('<b>Parking fine</b>', 1)):
        d.wait_for_selector('#fixes [data-fix]', timeout=9000); d.locator('#fixes [data-fix]', has_text=w).click(); G.locator('.stg-big').wait_for(timeout=4000)
        assert G.locator('.stg-head').inner_text().replace('\n', ' ') == w and G.locator('.own-big li.on b').inner_text() == str(k) and G.locator('.own-rv').count() == 0
        box = G.locator('.stg-big').evaluate("e => { const R = q => e.querySelector(q).getBoundingClientRect(), h = R('.stg-head'), o = R('.own-big'); return [e.querySelector('.stg-head').scrollWidth <= e.clientWidth + 1, h.top >= 0, h.bottom <= o.top, o.bottom <= innerHeight] }"); assert all(box), (w, box)
    st.pg.wait_for_timeout(2300); st.pg.keyboard.press('PageDown'); G.locator('.own-rv.named').wait_for(timeout=4000); assert st.pg.evaluate('show.at') == at
    d.locator('#fixes [data-fix]').first.click(); G.locator('.stg-big').wait_for(timeout=4000); d.locator('#fixes [data-fix]').first.click(); G.locator('.own-rv.named').wait_for(timeout=4000)
    st.keys('h'); assert G.locator('.stg-big').count() == 0 and not st.errors, st.errors


def test_a_laptop_leads_with_the_finding_and_says_where_the_room_stands(show, browser):
    S, base = show; s = S.create('Cambridge Judge EMBA', PRE); code, key = s['code'], s['secret']; ph = browser.new_page(viewport={'width': 1440, 'height': 760}); errs = []; ph.on('pageerror', lambda e: errs.append(str(e)))
    ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait'); toks = [S.join(code)['token'] for _ in range(4)]
    est = "const e=document.querySelector('#est');e.value=35;e.dispatchEvent(new Event('input',{bubbles:true}))"; sure = "const e=document.querySelector('#fc');e.value=90;e.dispatchEvent(new Event('input',{bubbles:true}))"
    for cid, act, others, want, tick in (('civic-wallet-rank', lambda: ph.click('[data-rank="0"][data-dir="1"]'), [[0, 1, 2]] * 4, 'Nobody in this room had it right.', 0), ('civic-wallet-experts', lambda: (ph.keyboard.press('1'), ph.evaluate(sure)), [90, 20, 80, 30], 'You and 2 others in this room had it right.', 1),
                                         ('misperceived-norms-support', lambda: ph.evaluate(est), [40, 40, 50, 60], 'The room’s middle guess was 40%.', 0), ('bz08', lambda: (ph.keyboard.press('1'), ph.evaluate(sure)), [90, 20, 80, 30], '2 of 5 in this room had it right.', 0)):
        S.control(code, key, 'open', cid); ph.wait_for_selector('#lock-btn', timeout=9000); act(); ph.wait_for_timeout(150)
        for t, a in zip(toks, others): S.submit(code, t, a, None, cid)
        ph.click('#lock-btn'); ph.wait_for_timeout(900); S.control(code, key, 'reveal'); ph.wait_for_selector('.lap-rv .reveal-title', timeout=9000)
        t = ph.inner_text('.lap-rv'); right = cl.CHALLENGES[cid]['answerTitle']
        assert ph.inner_text('.lap-rv h1').replace('\n', ' ') == right and 'did not match' not in t and ph.locator('.lap-hit').count() == tick, t
        assert want in t, t
    S.control(code, key, 'results'); ph.wait_for_selector('.rm-found', timeout=9000)
    assert ph.inner_text('.felt').replace('\n', ' ') == 'You felt at least 80% sure twice and were right once.' and not errs, errs
    ph.close()


def test_the_place_of_the_show_survives_a_browser_that_lost_its_memory(show, browser):
    st = Stage(browser, *show); S, base = show; st.keys('6', 'Enter'); st.keys('6', 'Enter'); st.pg.wait_for_function("() => show.steps[show.at].name === 'Page 6'"); st.pg.wait_for_timeout(400); at = st.pg.evaluate('show.at'); url = st.pg.url
    kept = json.loads(app.show_file().read_text(encoding='utf-8')); assert kept['at'] == at and kept['code'] == st.s['code'] and st.s['secret'] not in json.dumps(kept)
    blob = base64.urlsafe_b64encode(json.dumps(st.s).encode()).decode().rstrip('='); pg = browser.new_context(viewport={'width': 1280, 'height': 720}).new_page(); pg.goto(base + '/show#launch=' + blob); pg.wait_for_function('() => window.show', timeout=20000)
    assert pg.evaluate('show.at') == at
    other = S.create('x', PRE); blob = base64.urlsafe_b64encode(json.dumps(other).encode()).decode().rstrip('='); q = browser.new_context().new_page(); q.goto(base + '/show#launch=' + blob); q.wait_for_function('() => window.show', timeout=20000); assert q.evaluate('show.at') == 0   # another class starts at its own beginning
    body = json.dumps({'at': 3}).encode()
    for h in ({'Host': 'brave-lemon.trycloudflare.com'}, {'CF-Connecting-IP': '1.2.3.4'}):
        with pytest.raises(urllib.error.HTTPError) as e: urllib.request.urlopen(urllib.request.Request(base + '/show/at', data=body, headers={'Content-Type': 'application/json', **h}))
        assert e.value.code == 404
    pg.close(); q.close()


def test_an_earlier_page_comes_back_to_the_fixes_and_a_black_screen_opens_nothing(show, browser):
    st = Stage(browser, *show); page = lambda: st.pg.evaluate("(d => d.starts.filter(x => x <= d.i + 1).length)(document.querySelector('#deck').contentWindow.live)")
    st.until('Page 16'); st.keys('b'); assert st.pg.evaluate("document.body.classList.contains('off')")
    st.keys('PageDown'); assert st.name() == 'Page 16' and not st.pg.evaluate("document.body.classList.contains('off')")   # the first press only brings the picture back
    for _ in range(12):
        if (st.step()['kind'], st.step().get('id')) == ('reveal', 'own-fix-poll'): break
        st.answer(); st.forward()
    own = st.name(); assert st.step()['id'] == 'own-fix-poll'; st.keys('1', '4', 'Enter'); assert page() == 14 and st.name() == own
    for _ in range(3): st.keys('PageDown')
    assert st.name() == own and st.pg.evaluate('show.side') == 'game'   # its two other clicks, then the fixes again
    for _ in range(3): st.keys('PageUp')
    seen = [st.name()]
    for _ in range(12):
        if st.name() == own and st.step()['kind'] == 'reveal': break
        st.keys('PageDown'); seen.append(st.name())
    assert st.name() == own and not any('Results' in x for x in seen) and not st.errors, (seen, st.errors)


def test_a_later_page_shown_early_comes_back_and_no_decision_is_lost(show, browser):
    st = Stage(browser, *show); st.until('Page 7'); st.keys('1', '4', 'Enter'); assert st.name() == 'Page 7'
    for _ in range(3): st.keys('PageDown')
    assert st.name() == 'Page 7'; st.forward(); assert st.step()['kind'] == 'open' and st.step()['id'] == 'misperceived-norms-support' and not st.errors, st.errors


def test_the_talk_runs_to_the_end_when_nobody_can_join(show, browser):
    """No link, no laptops: the questions are put to the room by voice, the study has the reveal to itself, and the screens that show nothing but the room are left out."""
    st = Stage(browser, *show, n=0); seen, wide = [st.name()], []; n = st.pg.evaluate('show.steps.length')
    while st.pg.evaluate('show.at') < n - 1:
        assert st.forward() >= 1, st.name(); seen.append(st.name()); k = st.step()['kind']; g = st.pg.frame_locator('#game')
        if k == 'open':   # the answers to choose from stand on the projector, because no laptop shows them
            c = cl.CHALLENGES[st.step()['id']]; assert g.locator('.count-row').is_hidden() and g.locator('ol.present-opts li').first.is_visible() == (c['format'] in ('choice', 'poll') and not c.get('mirror')) if g.locator('ol.present-opts li').count() else True, st.name()
        if k == 'reveal':
            assert g.locator('.stg-panel').count() == 1 and 'This room' not in g.locator('.stg-panels').inner_text() or g.locator('.stg-panel.stg-wide').count(), st.name()
            wide.append(g.locator('.stg-panel').first.evaluate('e => e.getBoundingClientRect().width / innerWidth'))
    assert seen[-1] == 'Page 17' and len(wide) == 8 and min(wide) > .8, (seen, wide)
    assert not {'Results', 'Results, top three', 'The brakes fail, stopped', 'The brakes fail, with a message, result', 'Your next fix, result'} & set(seen), seen
    assert not st.errors, st.errors


def test_the_buttons_of_a_clicker_never_load_the_show_again_or_leave_the_full_screen(show, browser):
    st = Stage(browser, *show); st.until('Page 3'); st.pg.evaluate('window.mark = 1'); full = lambda: st.pg.evaluate('!!document.fullscreenElement')
    st.keys('F5'); assert full() and st.name() == 'Page 3'   # its start button
    st.keys('Shift+F5'); assert full() and st.pg.evaluate('window.mark') == 1
    st.pg.evaluate('document.exitFullscreen()'); st.pg.wait_for_timeout(200); st.forward(); st.pg.wait_for_timeout(500); assert full() and st.name() == 'Page 4'   # its stop button, then forward
    st.keys('f'); assert not full(); st.forward(); st.pg.wait_for_timeout(500); assert not full() and not st.errors, st.errors   # F means it


def test_the_private_screen_says_when_the_clicker_is_in_another_window(show, browser):
    st = Stage(browser, *show); st.forward()
    with st.pg.expect_popup() as pop: st.pg.keyboard.press('m')
    d = pop.value; d.wait_for_timeout(900); assert d.is_hidden('#skip')
    for w in (d, st.pg): w.evaluate('document.hasFocus = () => false')
    d.wait_for_timeout(600); assert 'Click here once' in d.text_content('#skip')
    st.pg.evaluate('document.hasFocus = () => true'); d.wait_for_timeout(600); assert d.is_hidden('#skip') and not st.errors, st.errors


def test_the_clock_follows_cambridge_in_any_time_zone(show, browser):
    for zone in ('America/New_York', 'Europe/Berlin', 'Europe/London'):
        ctx = browser.new_context(viewport={'width': 1280, 'height': 720}, timezone_id=zone); ctx.clock.install(time='2027-02-12T15:00:00Z')
        S, base = show; s = S.create('C', PRE); pg = ctx.new_page(); blob = base64.urlsafe_b64encode(json.dumps({**s, 'public': ''}).encode()).decode().rstrip('=')
        pg.goto(base + '/show#launch=' + blob); pg.clock.run_for(3000); pg.wait_for_function('() => window.show', timeout=20000); assert 14.9 < pg.evaluate('show.minutes()') < 16, zone; ctx.close()


def test_the_closing_screen_is_as_large_on_a_full_hd_projector(show, browser):
    st = Stage(browser, *show); S = st.S; S.control(st.s['code'], st.s['secret'], 'open', 'own-fix-poll')
    for i, t in enumerate(st.toks): S.submit(st.s['code'], t, i % 4, None, 'own-fix-poll', 'Late fee')
    S.control(st.s['code'], st.s['secret'], 'reveal'); share = []
    for w, h in ((1280, 720), (1920, 1080)):
        ctx = browser.new_context(viewport={'width': w, 'height': h}); pg = st.open(ctx); g = pg.frame_locator('#game'); g.locator('.own-rv').wait_for(); pg.wait_for_timeout(800)
        share.append(g.locator('.own-rv b').first.evaluate('e => e.getBoundingClientRect().height / innerHeight'))
        assert g.locator('.own-rv').evaluate('e => Math.max(...[...e.children].map(x => x.getBoundingClientRect().bottom)) <= innerHeight'); ctx.close()
    assert abs(share[0] - share[1]) < .01 and not st.errors, share
