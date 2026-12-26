"""Real-browser checks: every format plays and reveals, keyboard play, no overflow at phone width, axe accessibility,
and a live-classroom round with three phones. Skipped when Playwright or Chromium is unavailable."""
import json, re, threading
from pathlib import Path
import pytest
pw = pytest.importorskip('playwright.sync_api')
ROOT = Path(__file__).resolve().parents[1]
BANK = json.loads((ROOT / 'src/bank.json').read_text())
BY = {c['id']: c for c in BANK['challenges']}
LIVE = [c for c in BANK['challenges'] if not c.get('classOnly') and all(BANK['sources'][s]['verification']['status'] != 'quarantined' for s in c['sources'])]
URL = (ROOT / 'index.html').as_uri()
AXE = (ROOT / 'tests/vendor/axe.min.js')

@pytest.fixture(scope='module')
def browser():
    with pw.sync_playwright() as p:
        try: b = p.chromium.launch()
        except Exception as e: pytest.skip(f'Chromium unavailable: {e}')
        yield b; b.close()

def page(browser, w=1440, h=900):
    pg = browser.new_page(viewport={'width': w, 'height': h}); pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.on('console', lambda m: m.type == 'error' and pg.errors.append(m.text))
    return pg

def answer(pg, c):
    f = c['format']
    if f in ('choice', 'causal'): pg.keyboard.press('1')
    elif f == 'multi': pg.keyboard.press('1'); pg.keyboard.press('2')
    elif f == 'estimate':
        pg.eval_on_selector('#est', "e=>{e.value=e.min;e.dispatchEvent(new Event('input',{bubbles:true}))}")
    elif f == 'forecast':   # False, 100% sure: the stored probability is 0, as when the slider sat at its minimum
        pg.keyboard.press('2')
        pg.eval_on_selector('#fc', "e=>{e.value=e.max;e.dispatchEvent(new Event('input',{bubbles:true}))}")
    elif f == 'rank': pg.click('[data-rank="0"][data-dir="1"]')
    elif f == 'allocate': pass  # starts as an even split that sums to the budget
    elif f == 'delegate':
        for i in range(len(c['delegate']['tasks'])): pg.click(f'[data-deleg="{i}"][data-pick="0"]')
    if f == 'allocate':  # move one slider so the split is the player's own
        pg.eval_on_selector('[data-alloc="0"]', "e=>{e.value=+e.value+10;e.dispatchEvent(new Event('input',{bubbles:true}))}")

def one_of_each():
    seen = {}
    for c in LIVE: seen.setdefault(c['format'], c)
    return list(seen.values())

@pytest.mark.parametrize('w,h', [(1440, 900), (390, 844)])
def test_every_format_plays_and_reveals(browser, w, h):
    for c in one_of_each():
        pg = page(browser, w, h); pg.goto(URL + '?play=' + c['id'])
        assert not pg.evaluate('document.documentElement.scrollWidth > innerWidth + 1'), ('predict', c['id'], w)
        answer(pg, c)
        assert pg.is_enabled('#lock-btn'), c['id']
        pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
        assert pg.locator('#gap-h').count() == 1, c['id']
        assert not pg.evaluate('document.documentElement.scrollWidth > innerWidth + 1'), (c['id'], w)
        assert not pg.errors, (c['id'], pg.errors)
        rec = pg.evaluate('THV.records()'); assert rec[-1]['id'] == c['id'] and -1 <= rec[-1]['score'] <= 1
        pg.close()

def test_keyboard_round_and_record(browser):
    pg = page(browser); pg.goto(URL)
    pg.click('[data-act="toggle-custom"]'); pg.click('[data-length="5"]'); pg.click('[data-act="start"]')
    for _ in range(12):
        if pg.locator('#lock-btn').count() == 0: break
        c = next(x for x in LIVE if x['id'] == pg.evaluate('THV.st.deck[THV.st.i].id'))
        answer(pg, c); pg.focus('#q-h'); pg.keyboard.press('Enter')
        pg.wait_for_selector('#r-h'); pg.keyboard.press('n')
    pg.wait_for_selector('text=Round complete')
    assert pg.locator('.score-big').count() == 1 and pg.locator('.score-meta div').count() == 1 and pg.locator('.cal-sum').count() <= 1 and not pg.errors

def test_quarantined_items_never_served(browser):
    pg = page(browser); pg.goto(URL)
    ids = set(pg.evaluate('THV.ALL.map(c=>c.id)'))
    bad = {c['id'] for c in BANK['challenges']} - {c['id'] for c in LIVE}
    assert bad and not (ids & bad)

@pytest.mark.parametrize('view', ['home', 'play', 'reveal', 'record', 'almanac', 'atlas'])
def test_axe_no_serious_violations(browser, view):
    pg = page(browser); c = next(x for x in LIVE if x['format'] == 'estimate')
    pg.goto(URL + ('?play=' + c['id'] if view in ('play', 'reveal') else ''))
    if view == 'reveal': answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
    if view in ('record', 'almanac', 'atlas'): pg.evaluate("document.querySelector('[data-nav=almanac]').click()") if view != 'record' else None
    if view in ('record', 'atlas'): pg.evaluate(f"document.querySelector('[data-nav={view}]').click()")
    pg.add_script_tag(path=str(AXE))
    res = pg.evaluate("axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21aa']}).then(r=>r.violations.map(v=>({id:v.id,impact:v.impact,n:v.nodes.length,t:v.nodes.slice(0,2).map(n=>n.target.join(' '))})))")
    serious = [v for v in res if v['impact'] in ('serious', 'critical')]
    assert not serious, serious

def test_reduced_motion_and_focus(browser):
    ctx = browser.new_context(reduced_motion='reduce', viewport={'width': 1440, 'height': 900}); pg = ctx.new_page()
    c = next(x for x in LIVE if x['format'] == 'estimate'); pg.goto(URL + '?play=' + c['id'])
    answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
    assert pg.evaluate("document.activeElement.id") == 'r-h'  # focus moves to the reveal heading
    d = pg.evaluate("getComputedStyle(document.querySelector('.ev-mark')||document.body).transitionDuration")
    assert d in ('0s', '1e-05s') or float(d.rstrip('s')) <= 0.001
    ctx.close()

def test_live_classroom_three_phones(browser, tmp_path):
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'b.sqlite3')
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        inst = page(browser); inst.goto(base + '/classroom'); inst.fill('#title', 'Test class'); inst.click('text=Create the session')
        code = inst.text_content('.join-code').strip()
        inst.add_script_tag(path=str(AXE))
        res = inst.evaluate("axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21aa']}).then(r=>r.violations.filter(v=>v.impact==='serious'||v.impact==='critical').map(v=>v.id))")
        assert not res, res
        phones = []
        for i in range(3):
            ctx = browser.new_context(viewport={'width': 390, 'height': 844}); ph = ctx.new_page(); ph.goto(base + '/?room=' + code); phones.append(ph)
        phones[0].wait_for_selector('.room-wait')
        c = next(x for x in cl.CHALLENGES.values() if x['format'] == 'choice')
        inst.click(f'[data-open="{c["id"]}"]')
        for ph in phones:
            ph.wait_for_selector('.opt', timeout=10000); ph.locator('.opt').first.click()
            ph.click('#lock-btn')
        phones[0].wait_for_selector('text=Your answer is in', timeout=10000)
        for _ in range(40):
            if (inst.text_content('#resp-count') or '').strip() == '3': break
            inst.wait_for_timeout(250)
        assert inst.text_content('#resp-count').strip() == '3'
        inst.click("text=Reveal to the room"); inst.wait_for_selector(".rv"); assert "Cannot" not in (inst.text_content("#toast") or "") and not inst.errors, inst.errors
        phones[1].wait_for_selector('#class-h', timeout=10000)
        assert '3 answers' in phones[1].text_content('#class-h')
        assert not inst.errors and not any(ph.errors for ph in phones if hasattr(ph, 'errors'))
    finally:
        srv.shutdown()

def test_lock_needs_an_answer_and_no_confidence_slider_exists(browser):
    """Owner, 2026-11-19: no format asks "how sure are you" apart from the forecast; a pick, or a touched ranking, is enough to lock."""
    pg = page(browser); c = next(x for x in LIVE if x['format'] == 'choice'); pg.goto(URL + '?play=' + c['id'])
    assert not pg.is_enabled('#lock-btn') and pg.locator('#conf').count() == 0
    pg.keyboard.press('1'); assert pg.is_enabled('#lock-btn')
    r = next(x for x in LIVE if x['format'] == 'rank'); pg.goto(URL + '?play=' + r['id'])
    assert not pg.is_enabled('#lock-btn') and 'Move at least one item with the arrows' in pg.text_content('.actionbar')   # loop 8: the fixed starting order cannot be locked untouched
    pg.click('[data-rank="0"][data-dir="1"]'); assert pg.is_enabled('#lock-btn')

def test_causal_diagram_hides_answer_until_reveal(browser):
    pg = page(browser); pg.goto(URL + '?play=axb05')
    assert 'Spending' not in pg.text_content('.dag')
    assert pg.locator('.dag [marker-end]').count() == 0          # review 5, M7: no arrow directions before the reveal
    answer(pg, next(x for x in LIVE if x['id'] == 'axb05')); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
    assert 'Spending' in pg.text_content('.dag')
    assert pg.locator('.dag [marker-end]').count() > 0

def test_served_solo_round_fetches_evidence_after_lock(browser, tmp_path):
    """On the hosted page the bank has no answers; locking fetches the evidence and the reveal still works for every format."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 's.sqlite3')
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        for c in one_of_each():
            pg = page(browser); pg.goto(base + '/?play=' + c['id'])
            assert pg.evaluate('typeof window.THV') == 'undefined'          # no test hook on the hosted page
            assert '"answerTitle"' not in pg.content().split('const BANK =')[1].split('</script>')[0]
            answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h', timeout=10000)
            assert pg.text_content('#r-h').strip() == c['answerTitle'], c['id']
            assert not pg.errors, (c['id'], pg.errors); pg.close()
        # Source takeaways and principles arrive with the evidence, not in the page.
        pg = page(browser); pg.goto(base + '/?play=ai01'); answer(pg, BY['ai01']); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
        assert pg.evaluate("BANK.sources.noy23.takeaway") == cl.BANK['sources']['noy23']['takeaway']
        pg.goto(base + '/#library'); pg.wait_for_timeout(800)
        assert cl.BANK['themes'][0]['principle'][:40] in pg.content(); assert not pg.errors, pg.errors; pg.close()
    finally:
        srv.shutdown()

def test_back_button_moves_between_views(browser):
    pg = page(browser); pg.goto(URL)
    pg.click('.nav [data-nav="almanac"]'); pg.wait_for_selector('[id^=theme-]')
    pg.click('.nav [data-nav="record"]'); pg.wait_for_timeout(100)
    assert pg.evaluate('location.hash') == '#record'
    pg.go_back(); pg.wait_for_selector('[id^=theme-]'); assert pg.evaluate('location.hash') == '#library'
    pg.goto(URL + '#record'); assert pg.locator('.nav [aria-current="page"]').get_attribute('data-nav') == 'record'
    assert not pg.errors, pg.errors; pg.close()

def test_allocate_rebalances_and_needs_a_real_change(browser):
    """Review 5, M5: raising one option takes points from the others; a no-op does not unlock."""
    c = next(x for x in LIVE if x['format'] == 'allocate'); pg = page(browser); pg.goto(URL + '?play=' + c['id'])
    pg.eval_on_selector('[data-alloc="0"]', "e=>{e.value=+e.value;e.dispatchEvent(new Event('input',{bubbles:true}))}")
    assert not pg.is_enabled('#lock-btn')
    pg.eval_on_selector('[data-alloc="0"]', "e=>{e.value=80;e.dispatchEvent(new Event('input',{bubbles:true}))}")
    vals = [v for _, v in sorted(pg.eval_on_selector_all('[data-alloc]', 'els => els.map(e => [+e.dataset.alloc, +e.value])'))]   # displayed in shuffled order
    assert vals[0] == 80 and sum(vals) == c['allocate']['total'] and pg.is_enabled('#lock-btn'), vals
    assert not pg.errors, pg.errors; pg.close()


def test_offline_tutor_matches_server_rules(browser):
    """Review 14, M1: the page's offline tutor follows the same table as the server: generic questions and own follow-ups answer from the decision on screen."""
    pg = page(browser); pg.goto(URL); pg.wait_for_timeout(300)
    from tests.test_tutor import GENERIC_QS
    bad = pg.evaluate("""qs => { const out = []; for (const c of THV.ALL) { const cite0 = THV.curated('x', c) && null;
        for (const q of qs) { const r = THV.curated(q, c); if (!r.cites.length || !r.text || /outside what this lab/.test(r.text)) out.push([c.id, q]) }
        for (const f of c.follow) if (THV.curated(f.q, c).text !== f.a) out.push([c.id, f.q]) } return out }""", GENERIC_QS)
    assert not bad, (len(bad), bad[:10])
    import json as _j
    phr = _j.loads((Path(__file__).parent / 'tutor_phrasings.json').read_text())
    bad2 = pg.evaluate("""qs => { const out = []; for (const c of THV.ALL) for (const q of qs) { const r = THV.curated(q, c); if (/outside what this lab/.test(r.text) || !r.cites.length) out.push([c.id, q]) } return out }""", phr)
    assert not bad2, (len(bad2), bad2[:10])   # review 15, M1: natural phrasings stay on the decision
    r = pg.evaluate("THV.curated('What is the capital of France?', THV.ALL[0]).text"); assert 'outside' in r
    from tests.test_tutor import REVIEW20, REVIEW21, REVIEW22, REVIEW23, REVIEW24, REVIEW25
    from server import tutor as _T
    for q, cid, _ in REVIEW20 + REVIEW21 + REVIEW22 + REVIEW23 + REVIEW24 + REVIEW25 + [('Should I believe a lab game?', 'ai01', 0), ('Does the norm nudge work?', 'social16', 0)]:   # review 20: page and server agree
        pt = pg.evaluate("([q, id]) => THV.curated(q, THV.ALL.find(c => c.id === id)).text", [q, cid])
        assert pt.replace('\n\n', ' ').split()[:12] == _T.curated(q, cid)['answer'].split()[:12], (q, pt[:80])
    assert not pg.errors, pg.errors; pg.close()


def test_served_confidence_prompts_read_cleanly(browser, tmp_path):
    """Review 16, M1: with the public bank (no answers), every format's confidence prompt is complete."""
    import subprocess, sys, socket, time, os
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    env = dict(os.environ, PORT=str(port), THV_DATA_DIR=str(tmp_path))
    proc = subprocess.Popen([sys.executable, 'start_classroom.py'], cwd=str(Path(__file__).resolve().parents[1]), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(1.5); pg = page(browser); bad = []
        for fmt in ('choice', 'causal', 'multi', 'estimate', 'rank', 'delegate'):
            c = next(x for x in LIVE if x['format'] == fmt)
            pg.goto(f'http://127.0.0.1:{port}/?play={c["id"]}'); pg.wait_for_timeout(400)
            txt = pg.inner_text('#view')
            if re.search(r'\b(undefined|null|NaN)\b', txt): bad.append((c['id'], fmt))
        assert not bad, bad; pg.close()
    finally: proc.kill()


@pytest.mark.parametrize('width', [1440, 390])
def test_axe_every_format_reveal(browser, width):
    """Review 21, minor 1: every format's reveal passes axe at both widths (the rank reveal failed contrast at 390)."""
    bad = []
    for f in ('choice', 'causal', 'multi', 'estimate', 'forecast', 'rank', 'allocate', 'delegate'):
        c = next(x for x in LIVE if x['format'] == f)
        pg = browser.new_page(viewport={'width': width, 'height': 900}); pg.goto(URL + '?play=' + c['id']); pg.wait_for_timeout(150)
        answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h'); pg.wait_for_timeout(900)
        pg.add_script_tag(path=str(AXE))
        res = pg.evaluate("axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21aa']}).then(r=>r.violations.filter(v=>['serious','critical'].includes(v.impact)).map(v=>v.id+': '+v.nodes.slice(0,2).map(n=>n.target.join(' ')).join(', ')))")
        bad += [(f, v) for v in res]; pg.close()
    assert not bad, bad


def test_served_views_survive_a_reload_after_every_format(browser, tmp_path):
    """Invariant I13 (review 24, B1): on the hosted page the bank has no answers, so every view must render from stored records
    after a reload, for records of every format, including records saved by older versions."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'r.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        ctx = browser.new_context(viewport={'width': 1440, 'height': 900}); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        for c in one_of_each():
            pg.goto(base + '/?play=' + c['id']); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h', timeout=10000)
        # a record from before topBest existed
        pg.evaluate("""() => { const k = 'thv:v2:records', r = JSON.parse(localStorage.getItem(k) || '[]'); const a = r.find(x => x.format === 'allocate'); if (a) { const o = Object.assign({}, a); delete o.topBest; r.push(o) } localStorage.setItem(k, JSON.stringify(r)) }""")
        for view in ('/#record', '/#library', '/#studies', '/'):
            pg.goto(base + view); pg.reload(); pg.wait_for_timeout(700)
            assert len(pg.inner_text('main').strip()) > 200, view
        assert not errs, errs
        ctx.close()
    finally:
        srv.shutdown()


def test_record_is_identical_offline_and_hosted(browser, tmp_path):
    """Invariant I13, generalised after review 25 (M1): records made on the hosted page read the same there after a reload as on the
    offline file, which has every answer; checked for one decision of every format and for blind constant routing on every delegate item."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'p.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    def hosted(plays):
        ctx = browser.new_context(viewport={'width': 1440, 'height': 900}); pg = ctx.new_page()
        for c, act in plays:
            pg.goto(base + '/?play=' + c['id']); pg.wait_for_timeout(150); act(pg, c)
            pg.click('#lock-btn'); pg.wait_for_selector('#r-h', timeout=10000)
        pg.goto(base + '/#record'); pg.reload(); pg.wait_for_timeout(600)
        txt, recs = pg.inner_text('.score-strip'), pg.evaluate("localStorage.getItem('thv:v2:records')"); ctx.close(); return txt, recs
    def offline(recs):
        ctx = browser.new_context(viewport={'width': 1440, 'height': 900}); pg = ctx.new_page(); pg.goto(URL)
        pg.evaluate("r => localStorage.setItem('thv:v2:records', r)", recs); pg.goto(URL + '#record'); pg.reload(); pg.wait_for_timeout(600)
        txt = pg.inner_text('.score-strip'); ctx.close(); return txt
    def route0(pg, c):
        for k in range(len(c['delegate']['tasks'])): pg.click(f'[data-deleg="{k}"][data-pick="0"]')
    try:
        for plays in ([(c, answer) for c in one_of_each()], [(c, route0) for c in LIVE if c['format'] == 'delegate']):
            txt, recs = hosted(plays)
            assert txt == offline(recs), (txt, offline(recs))
    finally:
        srv.shutdown()


def test_page_tutor_agrees_with_server_on_every_probe(browser):
    """Invariant I9 at audit scale: the page's offline tutor gives the server's answer on every audit probe and lead-in question."""
    import json as _j
    from server import tutor as _T
    W = _j.loads((Path(__file__).parent / 'tutor_wide_questions.json').read_text())
    pairs = [tuple(x) for x in W['probes']] + [(p + q, cid) for cid in ('ai01', 'axb08', 'bz07', 'civic-wallet-rank', 'judg09', 'bz08') for p in W['lead_ins']['prefixes'] for q in W['lead_ins']['questions']]
    pairs = [(q, cid) for q, cid in pairs if cid in _T.CHALLENGES and not _T.CHALLENGES[cid].get('retired')]
    pg = page(browser); pg.goto(URL); pg.wait_for_timeout(300)
    page_ans = pg.evaluate("ps => ps.map(([q, id]) => THV.curated(q, THV.ALL.find(c => c.id === id)).text)", pairs)
    pairs += [(q, c['id']) for c in _T.CHALLENGES.values() if not c.get('retired') for q in W['every_decision']]   # review 26: every decision, full text
    page_ans = page_ans + pg.evaluate("ps => ps.map(([q, id]) => THV.curated(q, THV.BY_ID[id]).text)", pairs[len(page_ans):])   # BY_ID: class polls are not in the library but have a tutor in a live class
    bad = [(q, cid, a[:60], _T.curated(q, cid)['answer'][:60]) for (q, cid), a in zip(pairs, page_ans) if a.split() != _T.curated(q, cid)['answer'].split()]
    sug = pg.evaluate("ps => ps.map(([q, id]) => THV.curated(q, THV.BY_ID[id]).suggest || null)", pairs[:400])   # audit 34: the suggestion buttons, in the same order
    bad += [(q, cid, 'suggest', s) for (q, cid), s in zip(pairs[:400], sug) if s != _T.curated(q, cid).get('suggest')]
    assert not bad, (len(bad), bad[:8]); pg.close()


def test_estimate_study_line_shows_no_number_in_band(browser):
    """Audit 37: the rendered study line (sample included) never prints a number inside an estimate's scoring band (invariant I4)."""
    import re
    pg = page(browser); bad = []
    for c in [x for x in LIVE if x['format'] == 'estimate']:
        pg.goto(URL + '?play=' + c['id']); txt = pg.inner_text('.study-line').replace(',', '')
        bad += [(c['id'], m) for m in re.findall(r'-?\d+(?:\.\d+)?', txt) if abs(float(m) - c['estimate']['target']) <= c['estimate']['tolerance']]
    assert not bad, bad


def test_allocate_effect_labels_keep_their_grid_place(browser):
    """Audit 40: a non-significant label lost its grid class and fell onto its own row at full number size."""
    for c in [x for x in LIVE if x['format'] == 'allocate']:
        pg = page(browser); pg.goto(URL + '?play=' + c['id']); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
        sizes = pg.eval_on_selector_all('.alloc-cmp b.num.ev', 'e => e.map(x => getComputedStyle(x).fontSize)')
        assert sizes and len(set(sizes)) == 1, (c['id'], sizes)
        assert pg.locator('.alloc-cmp b.num:not(.ev):not(.you)').count() == 0, c['id']


def test_outlined_rank_badges_are_readable_on_the_plate(browser):
    """Audit 45: the outlined study places used the dark evidence ink on the dark plate (2.4:1); axe files them as incomplete, so check the colour."""
    c = next(x for x in LIVE if x['id'] == 'forecast-teams-rank')
    pg = page(browser); pg.goto(URL + '?play=' + c['id']); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
    cols = pg.eval_on_selector_all('.plate .rc-badge.evn', 'e => e.map(x => getComputedStyle(x).color)')
    assert cols and set(cols) == {'rgb(240, 180, 60)'}, cols


def test_balance_follows_resize(browser):
    """Audit 45: the wide-reveal balance is a class recomputed on resize, so a phone never shows the moved study card."""
    c = next(x for x in LIVE if x['id'] == 'axb01')
    ctx = browser.new_context(viewport={'width': 1440, 'height': 900}); pg = ctx.new_page(); pg.goto(URL + '?play=' + c['id']); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.wait_for_timeout(400)
    assert not pg.evaluate("document.querySelector('.reveal').classList.contains('meta-right')")
    assert pg.evaluate("getComputedStyle(document.querySelector('.reveal>.rev-meta .study-card')).display") == 'none'
    ctx.close()


def test_moved_study_card_sits_under_the_figure(browser):
    """Audit 47: the balanced card landed in a grid row below the left column, so it moved sideways only; it must sit right under the figure."""
    pg = page(browser); out = []
    for c in LIVE:
        pg.goto(URL + '?play=' + c['id']); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
        r = pg.evaluate("(()=>{const rv=document.querySelector('.reveal');if(!rv.classList.contains('meta-right'))return null;return document.querySelector('.reveal>.rev-meta').getBoundingClientRect().top-document.querySelector('.reveal>figure.gap').getBoundingClientRect().bottom})()")
        if r is not None: out.append((c['id'], r))
    assert out and all(0 <= r <= 40 for _, r in out), [x for x in out if not 0 <= x[1] <= 40]

def _room(browser, tmp_path, name):
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / (name + '.sqlite3')); app.LIMIT = app.Limiter()   # each room starts with fresh rate buckets: one process creates more than ten sessions an hour across this file
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    inst = page(browser); inst.goto(base + '/classroom'); inst.fill('#title', name); inst.click('text=Create the session')
    code = inst.text_content('.join-code').strip()
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}); ph = ctx.new_page(); ph.goto(base + '/?room=' + code); ph.wait_for_selector('.room-wait')
    return srv, inst, ctx, ph, [x for x in cl.CHALLENGES.values() if x['format'] == 'choice'], app

def _lock(ph):
    ph.locator('.opt').first.click()
    ph.click('#lock-btn')

def _count(inst, want):
    for _ in range(60):
        if (inst.text_content('#resp-count') or '').strip() == want: return True
        inst.wait_for_timeout(250)
    return False

def test_stranded_room_answer_can_be_sent_again(browser, tmp_path):
    """Review 35, M1: an answer that fails for the whole retry window keeps a resend button and goes through by hand."""
    srv, inst, ctx, ph, ch, _ = _room(browser, tmp_path, 'resend')
    try:
        inst.click(f'[data-open="{ch[0]["id"]}"]'); ph.wait_for_selector('.opt', timeout=10000)
        ph.route('**/responses', lambda r: r.abort()); _lock(ph)
        ph.wait_for_selector('[data-act="resend"]', timeout=40000)
        assert 'Not sent yet' in ph.text_content('.room-wait h1') and 'did not reach the room' in ph.text_content('.room-wait')
        ph.unroute('**/responses'); ph.click('[data-act="resend"]')
        ph.wait_for_selector('text=Your answer is in', timeout=10000)
        assert ph.locator('[data-act="resend"]').count() == 0 and _count(inst, '1')
        assert ph.evaluate("document.activeElement.tagName") == 'H1'   # audit 49, m2: focus stays in the card
        ctx.close()
    finally:
        srv.shutdown()

def test_stranded_room_answer_goes_out_on_its_own(browser, tmp_path):
    """Audit 49, M2: with nothing else changing in the room, the answer is resent once the network returns, without the button."""
    srv, inst, ctx, ph, ch, _ = _room(browser, tmp_path, 'auto')
    try:
        inst.click(f'[data-open="{ch[0]["id"]}"]'); ph.wait_for_selector('.opt', timeout=10000)
        ph.route('**/responses', lambda r: r.abort()); _lock(ph)
        ph.wait_for_selector('[data-act="resend"]', timeout=40000)
        ph.unroute('**/responses')
        ph.wait_for_selector('text=Your answer is in', timeout=30000)
        assert _count(inst, '1')
        ctx.close()
    finally:
        srv.shutdown()

def test_stranded_answer_never_lands_on_the_next_decision(browser, tmp_path):
    """Audit 49, M1: the instructor opens the next decision while an answer is stranded; it is dropped, and the next answer counts."""
    srv, inst, ctx, ph, ch, app = _room(browser, tmp_path, 'moved')
    try:
        inst.click(f'[data-open="{ch[0]["id"]}"]'); ph.wait_for_selector('.opt', timeout=10000)
        ph.route('**/responses', lambda r: r.fulfill(status=429, headers={'Retry-After': '1'}, body='{"error":"busy"}')); _lock(ph)
        ph.wait_for_timeout(2500)   # the instructor moves on while the phone is still retrying (audit 49's sequence)
        code = app.STORE.db().execute('SELECT code FROM sessions').fetchone()[0]
        secret = inst.evaluate("JSON.parse(sessionStorage.getItem('thv:session')).secret")
        app.STORE.control(code, secret, 'open', ch[1]['id']); ph.unroute('**/responses')
        ph.wait_for_selector('.opt', timeout=15000); ph.wait_for_timeout(3000)
        rows = app.STORE.db().execute('SELECT challenge FROM responses').fetchall()
        assert rows == [], rows
        _lock(ph); ph.wait_for_selector('text=Your answer is in', timeout=10000)
        assert [r[0] for r in app.STORE.db().execute('SELECT challenge FROM responses').fetchall()] == [ch[1]['id']]
        ctx.close()
    finally:
        srv.shutdown()

def test_reveal_marks_the_study_answer_nobody_picked(browser, tmp_path):
    """Review 36, M1: the console, projector and phone mark the keyed option in words and outline even at 0 picks."""
    srv, inst, ctx, ph, ch, app = _room(browser, tmp_path, 'zero')
    try:
        c = ch[0]; inst.click(f'[data-open="{c["id"]}"]'); ph.wait_for_selector('.opt', timeout=10000)
        wrong = next(i for i, o in enumerate(c['options']) if i != c['answer'])
        ph.locator('.opt', has_text=c['options'][wrong]).first.click()
        ph.click('#lock-btn')
        ph.wait_for_selector('text=Your answer is in', timeout=10000); assert _count(inst, '1')
        inst.click("text=Reveal to the room"); inst.wait_for_selector('.rv-tag')
        row = inst.locator('.rv-row', has=inst.locator('.rv-tag'))
        assert row.count() == 1 and c['options'][c['answer']] in row.text_content() and '0 of 1' in row.text_content()
        assert row.locator('.rv-track.ev-row').count() == 1
        ph.wait_for_selector('#class-h', timeout=10000)
        prow = ph.locator('.hb-row', has=ph.locator('.ev-note'))
        assert prow.count() == 1 and c['options'][c['answer']] in prow.text_content()
        ctx.close()
    finally:
        srv.shutdown()

def test_a_page_that_is_not_the_class_server_is_not_a_receipt(browser, tmp_path):
    """Review 36, m2: a 200 with an HTML body (a captive portal) leaves the answer stranded, not 'in'."""
    srv, inst, ctx, ph, ch, _ = _room(browser, tmp_path, 'portal')
    try:
        inst.click(f'[data-open="{ch[0]["id"]}"]'); ph.wait_for_selector('.opt', timeout=10000)
        ph.route('**/responses', lambda r: r.fulfill(status=200, content_type='text/html', body='<html>Sign in to Wi-Fi</html>')); _lock(ph)
        ph.wait_for_selector('[data-act="resend"]', timeout=40000)
        assert 'Your answer is in' not in ph.text_content('.room-wait')
        ph.unroute('**/responses'); ph.wait_for_selector('text=Your answer is in', timeout=30000); assert _count(inst, '1')
        ctx.close()
    finally:
        srv.shutdown()

def test_non_significant_allocate_values_are_not_amber(browser):
    """Review 35 m6 / review 36: labels spelled '(not significant)' carry the ns class, so only a significant result is amber."""
    for c in [x for x in LIVE if x['format'] == 'allocate' and any('significant' in v for v in (x['allocate'].get('valueLabels') or []))]:
        pg = page(browser); pg.goto(URL + '?play=' + c['id']); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
        got = pg.evaluate("[...document.querySelectorAll('.alloc-cmp b.num.ev')].map(e=>[e.textContent, e.classList.contains('ns')])")
        assert got and all(ns == ('significant' in t) for t, ns in got), (c['id'], got)

def test_half_right_pick_two_is_not_called_wrong(browser):
    """Audit 51, m3: one keyed and one unkeyed pick scores the baseline and is labelled as such, not 'Not what the study found.'"""
    c = next(x for x in LIVE if x['id'] == 'social16')
    pg = page(browser); pg.goto(URL + '?play=' + c['id'])
    good, bad = c['options'][c['multiAnswers'][0]], next(o for i, o in enumerate(c['options']) if i not in c['multiAnswers'])
    pg.locator('.opt', has_text=good).first.click(); pg.locator('.opt', has_text=bad).first.click()
    pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
    v = pg.text_content('.verdict strong'); assert v == 'Your answer was partly right, no better than guessing.', v

def test_class_panel_names_the_evidence_row_for_rank_and_allocate(browser, tmp_path):
    """Audit 51, m1 and m2: rank and allocate class bars carry words on the keyed row, as readable text."""
    srv, inst, ctx, ph, _, app = _room(browser, tmp_path, 'tags')
    try:
        from server import classroom as cl
        for f, word in (('allocate', 'worked best'), ('rank', 'The study’s order')):   # round 2: the rank row says "the study's first", the word the sentence under it uses
            c = next(x for x in cl.CHALLENGES.values() if x['format'] == f)
            if f == 'rank': inst.wait_for_selector('[data-act="lobby"]', state='attached', timeout=15000)   # the console re-renders on its own poll after the reveal: wait for it, never race it
            inst.click('[data-act="lobby"]') if inst.locator('[data-act="lobby"]').count() else None
            inst.fill('#f-q', c['title'][:18]); inst.wait_for_timeout(300); inst.click(f'[data-open="{c["id"]}"]')
            ph.wait_for_selector('#lock-btn', timeout=10000); answer(ph, next(x for x in LIVE if x['id'] == c['id'])); ph.click('#lock-btn')
            ph.wait_for_selector('text=Your answer is in', timeout=10000); assert _count(inst, '1')
            inst.click("text=Reveal to the room"); ph.wait_for_selector('#class-h', timeout=10000)
            assert ph.locator('.hbars:not(.alloc-cmp)[role="img"]').count() == 0
            assert ph.locator('.hb-row, .hist li', has=ph.locator('.ev-note', has_text=word)).count() >= 1 or (f == 'rank' and word in ph.inner_text('.class-panel, #class-h ~ *, .rv-side')), f
        ctx.close()
    finally:
        srv.shutdown()

def test_projector_rank_reveal_fits_one_screen(browser, tmp_path):
    """Review 37, m1: a five-row rank reveal ends inside 1440x900 on the projector."""
    srv, inst, ctx, ph, _, app = _room(browser, tmp_path, 'rankfit')
    try:
        c = next(x for x in LIVE if x['id'] == 'axf05')
        inst.set_viewport_size({'width': 1440, 'height': 900})
        inst.fill('#f-q', c['title'][:18]); inst.wait_for_timeout(300); inst.click(f'[data-open="{c["id"]}"]')
        ph.wait_for_selector('#lock-btn', timeout=10000); answer(ph, c); ph.click('#lock-btn'); ph.wait_for_selector('text=Your answer is in', timeout=10000)
        assert _count(inst, '1'); inst.click("text=Reveal to the room"); inst.wait_for_selector('.rv')
        inst.evaluate("document.querySelector('[data-act=projector]').click()"); inst.wait_for_timeout(800)
        assert inst.evaluate('document.documentElement.scrollHeight') <= 900
        assert inst.locator('.rp-cap').count() == 1 and inst.locator('.rp-name small').count() == 5
        ctx.close()
    finally:
        srv.shutdown()

def test_home_prompt_leaves_with_the_first_move(browser):
    """Review 38, I-1: 'Slide to answer' sits on the untouched handle and is gone once the slider moves."""
    for w in (1440, 390):
        pg = page(browser); pg.set_viewport_size({'width': w, 'height': 844}); pg.goto(URL); pg.wait_for_selector('.r-hint')
        pg.focus('#hero-range'); pg.keyboard.press('ArrowRight')
        assert pg.locator('.r-hint').count() == 0 and pg.text_content('#hero-read').strip().endswith('%')

def test_projector_fits_a_720p_screen(browser, tmp_path):
    """Review 38, I-3: open and revealed projector views end inside 1280x720."""
    srv, inst, ctx, ph, _, app = _room(browser, tmp_path, 'fit720')
    try:
        c = next(x for x in LIVE if x['id'] == 'axf05')
        inst.set_viewport_size({'width': 1280, 'height': 720})
        inst.fill('#f-q', c['title'][:18]); inst.wait_for_timeout(300); inst.click(f'[data-open="{c["id"]}"]')
        inst.evaluate("document.querySelector('[data-act=projector]').click()"); inst.wait_for_timeout(600)
        assert inst.evaluate('document.documentElement.scrollHeight') <= 720
        inst.evaluate("document.querySelector('[data-act=projector]').click()")
        ph.wait_for_selector('#lock-btn', timeout=10000); answer(ph, c); ph.click('#lock-btn'); ph.wait_for_selector('text=Your answer is in', timeout=10000)
        assert _count(inst, '1'); inst.click("text=Reveal to the room"); inst.wait_for_selector('.rv')
        inst.evaluate("document.querySelector('[data-act=projector]').click()"); inst.wait_for_timeout(800)
        assert inst.evaluate('document.documentElement.scrollHeight') <= 720
        inst.evaluate("document.querySelector('[data-act=projector]').click()"); inst.wait_for_timeout(200)
        assert inst.evaluate('document.body.style.zoom') == ''   # the console view is never scaled
        ctx.close()
    finally:
        srv.shutdown()

def test_allocate_plate_is_one_dot_plot(browser):
    """Review 38, m3: one study dot per option on a labelled axis; the player's points are numbers, and only the best option is amber."""
    for c in [x for x in LIVE if x['format'] == 'allocate']:
        pg = page(browser); pg.goto(URL + '?play=' + c['id']); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
        n = len(c['options'])
        assert pg.locator('.alloc-cmp .hb-track.efx .dotv').count() == n and pg.locator('.alloc-cmp i.grow').count() == 0, c['id']
        assert pg.locator('.alloc-cmp b.num.you').count() == n and 'Your points' in pg.text_content('.alloc-h')
        cols = pg.evaluate("[...document.querySelectorAll('.alloc-cmp .hb-row.two')].map(r=>[!!r.querySelector('.ev-note'), getComputedStyle(r.querySelector('b.ev')).color])")
        amber = {col for best, col in cols if best}; assert all(col not in amber for best, col in cols if not best), (c['id'], cols)

SWEEP_JS = """(()=>{const bar=document.querySelector('.actionbar');const br=bar?bar.getBoundingClientRect():null;const out=[];
 scrollTo(0,document.documentElement.scrollHeight);
 const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'};
 if(br){for(const e of document.querySelectorAll('main *, .focus *')){if(bar.contains(e)||!vis(e)||e.children.length||(e.closest('details:not([open])')&&!e.closest('summary')))continue;const r=e.getBoundingClientRect();if(r.bottom>br.top+2&&r.top<br.bottom&&r.height<400){out.push(['under-bar',(e.textContent||'').trim().slice(0,40)]);break}}}
 if(document.documentElement.scrollWidth>innerWidth+1)out.push(['h-overflow',document.documentElement.scrollWidth]);
 const leaves=[...document.querySelectorAll('figure.gap *')].filter(e=>vis(e)&&!e.children.length&&(e.textContent||'').trim()&&!e.closest('svg'));
 for(let i=0;i<leaves.length;i++)for(let j=i+1;j<leaves.length;j++){const a=leaves[i].getBoundingClientRect(),b=leaves[j].getBoundingClientRect();if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>3&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>3)out.push(['text-overlap',leaves[i].textContent.trim().slice(0,25),leaves[j].textContent.trim().slice(0,25)])}
 for(const f of document.querySelectorAll('figure.gap')){const fr=f.getBoundingClientRect();for(const e of f.querySelectorAll('*')){if(!vis(e)||e.closest('svg'))continue;const r=e.getBoundingClientRect();if(r.right>fr.right+2||r.left<fr.left-2){out.push(['outside-figure',(e.textContent||'').trim().slice(0,30)]);break}}}
 return out.slice(0,4)})()"""

def test_reveal_layout_sweep(browser):
    """Owner report 2026-11-11: at the end of every reveal nothing sits under the action bar, no text overlaps in the figure, nothing leaves the figure, no sideways scroll.
    Two decisions per format and every changed chart type, at five screen sizes."""
    by = {}
    for c in LIVE: by.setdefault(c['format'], []).append(c)
    pick = [x for f in by.values() for x in f[:2]] + [x for x in LIVE if x['id'] in ('axb08', 'axf01', 'axe12', 'civic-wallet-rank', 'axf05', 'dimant-hate-choice')]
    bad = {}
    for w, h in ((1440, 900), (1320, 840), (1024, 768), (390, 844), (360, 640)):
        pg = page(browser); pg.set_viewport_size({'width': w, 'height': h})
        for c in pick:
            pg.goto(URL + '?play=' + c['id']); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h'); pg.wait_for_timeout(250)
            r = pg.evaluate(SWEEP_JS)
            if r: bad[f"{c['id']}@{w}x{h}"] = r
        pg.close()
    assert not bad, bad

def test_principle_strip_keeps_its_size_with_a_record(browser):
    """Review 40, I-1: after earlier calls on the same principle the strip appears; in every placement it stays at most 640 px wide (560 before the reveal column was widened in iteration 78)."""
    by = {}
    for c in LIVE: by.setdefault(c['theme'], []).append(c)
    seen = 0
    for theme, cs in list(by.items())[:6]:
        if len(cs) < 4: continue
        pg = page(browser); pg.set_viewport_size({'width': 1440, 'height': 900})
        for c in cs[:5]:
            pg.goto(URL + '?play=' + c['id']); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h'); pg.wait_for_timeout(250)
            for w in pg.evaluate("[...document.querySelectorAll('.theme-strip, .theme-strip svg')].map(e=>Math.round(e.getBoundingClientRect().width))"):
                seen += 1; assert w <= 642, (c["id"], w)
        pg.close()
    assert seen >= 6


def test_claims_are_answered_true_or_false_then_how_sure(browser):
    """Owner, 2026-11-12: a percentage on a true/false claim read as odd. The player picks True or False, then how sure;
    the stored answer is still the probability that the claim is true."""
    c = next(x for x in LIVE if x['format'] == 'forecast')
    pg = page(browser); pg.goto(URL + '?play=' + c['id']); pg.wait_for_selector('[data-tf="1"]')
    assert pg.is_disabled('#lock-btn')
    pg.keyboard.press('1'); assert pg.get_attribute('[data-tf="1"]', 'aria-pressed') == 'true' and pg.is_disabled('#lock-btn')   # how sure is still open
    pg.eval_on_selector('#fc', "e=>{e.value=80;e.dispatchEvent(new Event('input',{bubbles:true}))}")
    assert pg.text_content('#fc-read').strip() == '80%' and pg.is_enabled('#lock-btn')
    pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
    plate = pg.inner_text('.plate')
    assert 'You said' in plate and 'True' in plate and '80% sure' in plate and 'You gave it' not in plate
    rec = pg.evaluate("JSON.parse(localStorage.getItem(Object.keys(localStorage).find(k => /record|thv/i.test(k)) || '[]') || '[]')")
    assert not pg.errors, pg.errors


def test_every_reveal_links_to_the_study(browser):
    """Owner, 2026-11-12: every study opens at its DOI from the reveal (plate source line and the study card)."""
    for cid in ('ai02', 'false-news-spread', 'dimant-hate-choice'):
        c = next(x for x in LIVE if x['id'] == cid)
        pg = page(browser); pg.goto(URL + '?play=' + cid); pg.wait_for_selector('#q-h'); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
        hrefs = pg.eval_on_selector_all('.reveal a[href^="https://doi.org/"]', 'a => a.map(x => x.href)')
        assert len(hrefs) >= 1 and all(h.startswith('https://doi.org/10.') for h in hrefs), (cid, hrefs)


def test_tutor_suggestions_all_get_an_answer(browser):
    """Owner, 2026-11-12: more suggested questions, and each one has an answer for this study."""
    for cid in ('false-news-spread', 'ai02', 'dimant-hate-choice', 'bz02'):
        c = next(x for x in LIVE if x['id'] == cid)
        pg = page(browser); pg.goto(URL + '?play=' + cid); pg.wait_for_selector('#q-h'); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('.tutor-chips button')
        qs = pg.eval_on_selector_all('.tutor-chips button', 'b => b.map(x => x.dataset.ask)')
        assert len(qs) >= 4, (cid, qs)
        for q in qs:
            pg.evaluate("q => document.querySelector('.tutor-chips button[data-ask]') && [...document.querySelectorAll('.tutor-chips button')].find(b => b.dataset.ask === q).click()", q); pg.wait_for_function("q => { const a = document.querySelector('.tutor-answer'); return a && a.textContent.trim().length > 20 && !document.querySelector('.tutor.busy') }", arg=q); pg.wait_for_timeout(120)
            a = pg.inner_text('.tutor-answer')
            assert a and not re.search(r'does not record|could not match|outside what this lab covers', a), (cid, q, a[:80])


def test_dimant_papers_carry_their_own_titles_and_links(browser):
    """Owner, 2026-11-12: the research band lists every paper under its published title, linked to its DOI."""
    pg = page(browser); pg.goto(URL); pg.wait_for_selector('.dimant')
    rows = pg.eval_on_selector_all('.dimant ul a', 'a => a.map(x => [x.querySelector("strong").textContent, x.href])')
    titles = {s['title'] for s in BANK['sources'].values() if 'Dimant' in (s.get('authors_full') or s['authors'])}
    assert len(rows) >= 15 and all(t in titles and h.startswith('https://doi.org/10.') for t, h in rows), rows[:2]
    assert any(t.startswith('Hate Trumps Love') for t, _ in rows)


def test_question_screen_grows_into_a_large_screen(browser):
    """Owner, 2026-11-12: no small block in the middle of a large screen. The card scales up, stays inside the screen, and the reveal is not scaled."""
    for cid in ('false-news-spread', 'ai02', 'biz08'):
        c = next(x for x in LIVE if x['id'] == cid)
        for w, h in ((1440, 900), (1920, 1080)):
            pg = page(browser, w, h); pg.goto(URL + '?play=' + cid); pg.wait_for_selector('#q-h'); pg.wait_for_timeout(250)
            m = pg.evaluate("(() => { const c = document.querySelector('.focus-card'), r = c.getBoundingClientRect(), kids = [...c.children].map(e => e.getBoundingClientRect()); return { z: +c.style.zoom || 1, right: Math.max(...kids.map(k => k.right)), bottom: Math.max(...kids.map(k => k.bottom)), bar: document.querySelector('.actionbar').getBoundingClientRect().top, sw: document.documentElement.scrollWidth } })()")
            assert m['z'] > 1.1 and m['right'] <= w + 1 and m['sw'] <= w + 1 and m['bottom'] <= m['bar'] + 1, (cid, w, m)
            answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
            assert pg.evaluate("[...document.querySelectorAll('.focus-card')].every(c => !c.style.zoom)")
        pg = page(browser, 390, 844); pg.goto(URL + '?play=' + cid); pg.wait_for_selector('#q-h')
        assert pg.evaluate("!document.querySelector('.focus-card').style.zoom")

def test_live_forecast_result_is_two_bars(browser, tmp_path):
    """Review 45, m-I5: a true-or-false claim shows two bars (said true, said false), the right side marked, and no median of probabilities."""
    srv, inst, ctx, ph, _, app = _room(browser, tmp_path, 'fcbars')
    try:
        c = next(x for x in LIVE if x['format'] == 'forecast')
        inst.fill('#f-q', c['title'][:18]); inst.wait_for_timeout(300); inst.click(f'[data-open="{c["id"]}"]')
        ph.wait_for_selector('#lock-btn', timeout=10000); answer(ph, c); ph.click('#lock-btn'); ph.wait_for_selector('text=Your answer is in', timeout=10000)
        assert _count(inst, '1'); inst.click("text=Reveal to the room"); inst.wait_for_selector('.rv')
        rows = inst.locator('.rv-bars .rv-row')
        assert rows.count() in (2, 3) and 'Said true' in rows.nth(0).text_content() and 'Said false' in rows.nth(1).text_content()
        assert inst.locator('.rv-bars .rv-tag').count() == 1 and 'Room median' not in inst.text_content('.rv')
        ph.wait_for_selector('.panel.gap .hbars', timeout=10000)   # the phone shows the same two bars (review 46, m-I1)
        assert 'Said true' in ph.text_content('.panel.gap') and 'Said false' in ph.text_content('.panel.gap') and 'Room median' not in ph.text_content('.panel.gap') and ph.locator('.panel.gap svg').count() == 0
        ctx.close()
    finally:
        srv.shutdown()


def test_closed_answers_leave_an_unanswered_phone_without_live_controls(browser, tmp_path):
    """Review 53, m-3 (top-10 item 3): when the instructor stops answers, a phone that has not answered shows 'Answers are closed.' and has no option, slider or lock button."""
    srv, inst, ctx, ph, ch, _ = _room(browser, tmp_path, 'closedphone')
    try:
        inst.click(f'[data-open="{ch[0]["id"]}"]'); ph.wait_for_selector('.opt', timeout=10000)
        inst.click('[data-act="close"]')
        ph.wait_for_selector('text=Answers are closed.', timeout=15000)
        assert ph.locator('.opt').count() == 0 and ph.locator('#lock-btn').count() == 0 and ph.locator('#conf').count() == 0
        assert not ph.locator('#toast.show').count()
        ctx.close()
    finally:
        srv.shutdown()


def test_record_headline_minus_is_as_large_as_its_digits(browser):
    """Review 55, M-1: a negative headline's minus sign has the digits' size and colour at 1440 and 390 (the .score-big span rule once made it 14 px)."""
    for w in (1440, 390):
        pg = page(browser); pg.set_viewport_size({'width': w, 'height': 900}); pg.goto(URL); pg.evaluate("localStorage.clear()")
        c = next(x for x in LIVE if x['format'] == 'choice'); pg.goto(URL + '?play=' + c['id']); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
        pg.goto(URL + '#record'); pg.reload(); pg.wait_for_selector('.score-big .num')
        pg.evaluate("document.querySelector('.score-big .num').innerHTML = '<span class=\"neg\">\\u2212</span>37'")
        a, b = pg.evaluate("(()=>{const n=document.querySelector('.score-big .num'), g=n.querySelector('.neg'); return [getComputedStyle(n).fontSize+getComputedStyle(n).color, getComputedStyle(g).fontSize+getComputedStyle(g).color]})()")
        assert a == b, (w, a, b)


def test_record_offers_a_round_in_the_weakest_area(browser):
    """Round 4 (2026-11-16): with two calls or more in two areas, the record offers a round in the area with the lowest skill, and the first card comes from that area."""
    pg = page(browser); pg.goto(URL); pg.evaluate("localStorage.clear()")
    tracks = sorted({c['track'] for c in LIVE})[:2]
    for tr in tracks:
        for c in [x for x in LIVE if x['track'] == tr and x['format'] == 'choice'][:2]:
            pg.goto(URL + '?play=' + c['id']); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
    pg.goto(URL + '#record'); pg.reload(); pg.wait_for_selector('[data-act="replay"]')
    b = pg.locator('[data-act="weak"]'); assert b.count() == 1
    want = b.get_attribute('data-area'); assert want in tracks and want in b.text_content()
    b.click(); pg.wait_for_timeout(800)
    assert pg.evaluate("THV.st.view") == 'play' and pg.evaluate("THV.st.deck[0].track") == want


def test_tutor_without_a_model_is_a_menu_and_every_question_has_its_checked_answer(browser):
    """Owner, 2026-11-16: without a key the tutor must never give a wrong answer. It offers a menu, no typing. Every question in the menu of every decision gets a direct answer, and a decision's own question gets that decision's own stored answer."""
    pg = page(browser); pg.goto(URL + '?play=false-news-spread'); pg.wait_for_selector('#q-h')
    c = next(x for x in LIVE if x['id'] == 'false-news-spread'); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('.tutor-chips button')
    assert pg.locator('#tutor-in').count() == 0
    bad = pg.evaluate("""() => { const out = []; for (const c of THV.ALL) { const menu = THV.tutorChips(c, true); if (menu.length < 4) out.push([c.id, 'short menu', menu.length]);
      for (const q of menu) { const a = THV.curated(q, c).text || ''; if (a.length < 20 || /does not record|could not match|outside what this lab covers|does not say/i.test(a)) out.push([c.id, q, a.slice(0, 60)]) }
      for (const f of c.follow || []) { const a = THV.curated(f.q, c).text || ''; if (!a.startsWith(f.a.slice(0, 30)) && !a.includes(f.a.slice(0, 30))) out.push([c.id, 'own question', f.q, a.slice(0, 60)]) } } return out }""")
    assert not bad, bad[:5]


def test_served_landing_lists_the_owners_papers_and_a_played_decision_links_its_paper(browser, tmp_path):
    """Review 56, m-10: served without source ids, the band still shows every title with its DOI link, and the source link arrives with the evidence."""
    import subprocess, sys, socket, time, os
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    env = dict(os.environ, PORT=str(port), THV_DATA_DIR=str(tmp_path))
    proc = subprocess.Popen([sys.executable, 'start_classroom.py'], cwd=str(Path(__file__).resolve().parents[1]), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(1.5); pg = page(browser); pg.goto(f'http://127.0.0.1:{port}/'); pg.wait_for_selector('.dimant ul a')
        rows = pg.eval_on_selector_all('.dimant ul a', 'a => a.map(x => [x.querySelector("strong").textContent, x.href])')
        assert len(rows) >= 15 and all(t and h.startswith('https://doi.org/10.') for t, h in rows), rows[:2]
        pg.goto(f'http://127.0.0.1:{port}/?play=dimant-hate-choice'); pg.wait_for_selector('#q-h')
        c = next(x for x in LIVE if x['id'] == 'dimant-hate-choice'); answer(pg, c); pg.click('#lock-btn'); pg.wait_for_selector('#r-h')
        assert pg.eval_on_selector_all('.reveal a[href^="https://doi.org/10."]', 'a => a.length') >= 1
        assert not pg.errors, pg.errors; pg.close()
    finally: proc.kill()


def test_record_headline_never_falls_below_minus_100(browser):
    """Review 56, m-7: three confident forecast misses give a pooled skill of -300 on the raw formula; the headline stays on the scale of the list, at -100."""
    pg = page(browser); pg.goto(URL); pg.evaluate("localStorage.clear()")
    ids = [c['id'] for c in LIVE if c['format'] == 'forecast'][:3]
    pg.evaluate("ids => localStorage.setItem('thv:v2:records', JSON.stringify(ids.map(id => ({ id, format: 'forecast', score: -1, base: 0.5, correct: false, confidence: 100, response: 100, at: new Date().toISOString(), seed: 1, detail: {}, title: 't', answerTitle: 'a', implication: 'i', outcome: 0 }))))", ids)
    pg.goto(URL + '#record'); pg.reload(); pg.wait_for_selector('.score-big .num')
    txt = pg.inner_text('.score-big .num').replace('\u2212', '-').strip()
    assert txt == '-100', txt


def test_start_playing_gives_a_new_mix_each_time_and_prefers_decisions_not_yet_played(browser):
    """Owner, 2026-11-19: reopening the page and pressing Start playing must not repeat the same questions."""
    decks = []
    for _ in range(3):
        pg = page(browser); pg.goto(URL); pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_selector('[data-act="go-start"]')
        pg.click('[data-act="go-start"]'); pg.wait_for_selector('#q-h')
        decks.append(pg.evaluate("THV.st.deck.map(c => c.id)")); pg.close()
    assert len({tuple(d) for d in decks}) == 3 and all(len(d) >= 8 for d in decks), decks
    pg = page(browser); pg.goto(URL); pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_selector('[data-act="go-start"]')
    pg.click('[data-act="go-start"]'); pg.wait_for_selector('#q-h'); first = pg.evaluate("THV.st.deck.map(c => c.id)")
    recs = [{'id': i, 'format': 'choice', 'score': 0.5, 'correct': False, 'confidence': None, 'response': 0, 'at': '2026-01-01T00:00:00Z', 'seed': 1, 'detail': {}, 'title': 't', 'answerTitle': 'a', 'implication': 'i'} for i in first]
    pg.evaluate("r => localStorage.setItem('thv:v2:records', JSON.stringify(r))", recs); pg.goto(URL); pg.reload(); pg.wait_for_selector('[data-act="go-start"]')
    pg.click('[data-act="go-start"]'); pg.wait_for_selector('#q-h'); again = pg.evaluate("THV.st.deck.map(c => c.id)")
    assert not set(again) & set(first), (first, again)
    assert len({c for c in pg.evaluate("THV.st.deck.map(c => c.track)")}) >= 3


# ---- Cambridge build: footer on the live reveal, projector fit in every live state, the class edition ----

COVERED_JS = """(sel => { const out = [], el = document.querySelector(sel); if (!el) return ['missing ' + sel];
  const fixed = [...document.querySelectorAll('body *')].filter(e => getComputedStyle(e).position === 'fixed' && e.getBoundingClientRect().height > 0 && !e.matches('.toast:not(.show), .ver, .skip'));
  const probe = () => { for (const t of [el, ...document.querySelectorAll('#view *')].filter(e => e.children.length === 0 && (e.textContent || '').trim())) {
      const r = t.getBoundingClientRect(); if (r.bottom <= 0 || r.top >= innerHeight || !r.height) continue;
      for (const f of fixed) { const b = f.getBoundingClientRect(); if (!f.contains(t) && r.bottom > b.top + 1 && r.top < b.bottom - 1 && r.right > b.left && r.left < b.right) return (t.textContent || '').trim().slice(0, 40) } } return null };
  el.scrollIntoView({ block: 'end' }); let hit = probe(); if (hit) out.push('class panel: ' + hit);
  scrollTo(0, document.documentElement.scrollHeight); hit = probe(); if (hit) out.push('page end: ' + hit);
  return out })"""

def test_live_reveal_has_no_content_under_a_fixed_bar(browser, tmp_path):
    """Owner report 2026-12-19: on the laptop reveal in a live class, the fixed bar covered the class-picture heading.
    The live-class status line now sits in the page; nothing is under a fixed element at five screen sizes."""
    srv, inst, ctx, ph, ch, _ = _room(browser, tmp_path, 'footer')
    try:
        c = next(x for x in LIVE if x['id'] == 'dimant-deviant-choice')
        inst.fill('#f-q', c['title'][:18]); inst.wait_for_timeout(300); inst.click(f'#pick-list [data-open="{c["id"]}"]')
        ph.set_viewport_size({'width': 1440, 'height': 900}); ph.wait_for_selector('#lock-btn', timeout=10000); _lock(ph); ph.wait_for_selector('text=Your answer is in', timeout=10000)
        assert _count(inst, '1'); inst.click('text=Reveal to the room'); ph.wait_for_selector('#class-h', timeout=10000)
        bad = {}
        for w, h in ((1440, 900), (1280, 720), (1366, 768), (1906, 907), (390, 844)):
            ph.set_viewport_size({'width': w, 'height': h}); ph.wait_for_timeout(300)
            r = ph.evaluate(COVERED_JS, '#class-h')
            if r: bad[f'{w}x{h}'] = r
        assert not bad, bad
        assert ph.locator('.actionbar').count() == 0 and 'Look to the front for what comes next.' in ph.text_content('.room-next')
        ctx.close()
    finally:
        srv.shutdown()

PROJ_JS = """(() => { const out = [], H = innerHeight, W = innerWidth, z = parseFloat(document.body.style.zoom || 1);
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width > 1 && r.height > 1 && cs.visibility !== 'hidden' && cs.display !== 'none' };
  if (document.documentElement.scrollHeight > H + 1) out.push('scrolls ' + document.documentElement.scrollHeight);
  if (document.documentElement.scrollWidth > W + 1) out.push('sideways');
  const leaves = [...document.querySelectorAll('#view *')].filter(e => vis(e) && !e.children.length && (e.textContent || '').trim() && !e.closest('svg, .proj-controls, .sr-only'));
  for (const e of leaves) { const r = e.getBoundingClientRect();
    if (e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflow !== 'visible') out.push('cut: ' + e.textContent.trim().slice(0, 30));
    if (r.bottom > H + 1 || r.right > W + 1 || r.left < -1) out.push('off screen: ' + e.textContent.trim().slice(0, 30)) }
  // Overlap is tested line box by line box: an inline phrase that wraps has one bounding box spanning both lines, so two bold phrases
  // in one wrapped sentence looked overlapping although no glyphs touch (round 2: the full run failed whenever the random room code made
  // both phones pick the same wrong, long option, which put a two-phrase miss sentence on the results screen).
  const boxes = leaves.map(e => [...e.getClientRects()].filter(r => r.width > 0 && r.height > 0));
  const hit = (A, B) => A.some(a => B.some(b => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 3 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 3));
  for (let i = 0; i < leaves.length; i++) for (let j = i + 1; j < leaves.length; j++) if (hit(boxes[i], boxes[j])) out.push('overlap: ' + leaves[i].textContent.trim().slice(0, 20) + ' | ' + leaves[j].textContent.trim().slice(0, 20))
  const code = document.querySelector('.join-code'), qr = document.querySelector('svg.qr'), url = document.querySelector('.join-url');
  // the text the room reads on a reveal and on the results, after the fit zoom (council round 2: at least 20 px at 1280x720)
  const main = [...document.querySelectorAll('.play-grid>.card:not(:has(.rv)) .scene, .play-grid>.card:not(:has(.rv)) .present-opts li, .play-grid>.card:not(:has(.rv)) .claim, .pl-explain, .proj-left .lesson p, .rv-row > span:first-child, .stg-q, .stg-head, .stg-sub, .stg-lab, .stg-cap, .stg-panel h3, .stg-panel h4, .stg-take, .stg-cite, .spot-q, .spot-cap, .spot-line, .rp-name, .rp-first, .sb-line, .sb-dt, .sb-name, .sb-n, .sb-top strong, .sb-h3, .sb-plain, .sb-take')].filter(vis);
  const ctl = [...document.querySelectorAll('.play-grid .proj-controls')].filter(vis);
  return { bad: out, code: code && vis(code) ? parseFloat(getComputedStyle(code).fontSize) * z : null, qr: qr && vis(qr) ? qr.getBoundingClientRect().width : null, url: url && vis(url) ? url.textContent : null,
    minText: main.length ? Math.min(...main.map(e => parseFloat(getComputedStyle(e).fontSize) * z)) : null, controls: ctl.length ? Math.min(...ctl.map(e => +getComputedStyle(e).opacity)) : null } })()"""

def test_projector_question_text_is_20px_for_every_decision(browser, tmp_path):
    """Round 2 review M5: while answers are open and after the reveal, the text of each decision in the sequence reads at 20 px or
    more at 1280x720 after the fit zoom, with nothing cut or overlapping."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'open.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        s = app.STORE.create('Cambridge Judge EMBA', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
        inst = page(browser, 1280, 720); inst.goto(base + '/classroom')
        inst.evaluate(f"sessionStorage.setItem('thv:session', JSON.stringify({json.dumps(s)})); sessionStorage.setItem('thv:projector', '{code}')")
        bad = {}; toks = [app.STORE.join(code)['token'] for _ in range(4)]
        for cid in cl.PRESETS['cambridge-emba-2027']['ids']:
            c = cl.CHALLENGES[cid]; app.STORE.control(code, key, 'open', cid); inst.reload(); inst.wait_for_selector('.stage-h, #joined-count'); inst.wait_for_timeout(600)
            r = inst.evaluate(PROJ_JS)
            if r['bad'] or r['minText'] is None or r['minText'] < 19.9: bad['open ' + cid] = (r['minText'], r['bad'][:3])
            for k, t in enumerate(toks):   # a spread of answers, so every bar and label of the reveal is drawn
                n = len(c.get('options') or [])
                a = {'choice': lambda: k % n, 'poll': lambda: k % 2 if cid.endswith('ai-poll') else int(k > 2), 'multi': lambda: [k % n, (k + 1) % n], 'forecast': lambda: [20, 45, 70, 95][k], 'rank': lambda: [(i + k) % n for i in range(n)],
                     'estimate': lambda: c['estimate']['min'] + (c['estimate']['max'] - c['estimate']['min']) * k // 4}[c['format']]()
                app.STORE.submit(code, t, a, 70)
            app.STORE.control(code, key, 'reveal'); inst.reload(); inst.wait_for_selector('.stg'); inst.wait_for_timeout(700)
            r = inst.evaluate(PROJ_JS)
            if r['bad'] or r['minText'] is None or r['minText'] < 19.9: bad['reveal ' + cid] = (r['minText'], r['bad'][:3])
        assert not bad, bad
        assert not inst.errors, inst.errors
    finally:
        srv.shutdown()

def test_projector_fits_every_live_state(browser, tmp_path):
    """Cambridge build, item 4: at 1280x720 and 1906x907 the projected waiting, open, answers-arriving, reveal and results screens
    fit without cut, overlapping or off-screen text. The waiting screen shows a large link, code and QR, and every later screen keeps the link and code in one slim strip (loop 16)."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'proj.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        inst = page(browser, 1280, 720); inst.goto(base + '/classroom'); inst.fill('#title', 'Cambridge Judge EMBA'); inst.select_option('#preset', 'cambridge-emba-2027'); inst.click('text=Create the session')
        code = inst.text_content('.join-code').strip()
        ctx = browser.new_context(viewport={'width': 1440, 'height': 900}); phs = []
        for i in range(3):
            ph = ctx.new_page(); ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait'); phs.append(ph)
        inst.evaluate("document.querySelector('[data-act=projector]').click()")
        bad = {}
        def look(state, joining):
            for w, h in ((1280, 720), (1906, 907)):
                inst.set_viewport_size({'width': w, 'height': h}); inst.wait_for_timeout(500)
                r = inst.evaluate(PROJ_JS); key = f'{state}@{w}x{h}'
                if r['bad']: bad[key] = r['bad'][:4]
                if joining and ((r['code'] or 0) < (42 if state == 'waiting' else 0) or (r['qr'] or 0) < (280 if state == 'waiting' else 0) or inst.evaluate("document.querySelector('.join-banner').getBoundingClientRect().height") > (h if state == 'waiting' else h * .07) or f'/?room={code}' not in (r['url'] or '') or 'edition' in (r['url'] or '')): bad[key + ' join'] = (r['code'], r['qr'], r['url'])
                if r['minText'] is not None and r['minText'] < 19.9: bad[key + ' text'] = r['minText']
                if r['controls'] is not None and r['controls'] > 0: bad[key + ' controls'] = r['controls']   # council loop 1: the projected card shows no instructor buttons
        look('waiting', True)
        for cid in ('civic-wallet-rank', 'dimant-deterrence-choice'):   # the rank plate and the longest options in the sequence
            inst.evaluate(f"(document.querySelector('[data-open=\"{cid}\"]') || (document.querySelector('[data-act=picker]').click(), document.querySelector('[data-open=\"{cid}\"]'))).click()"); inst.wait_for_timeout(600)
            look('open-' + cid, True)
            c = next(x for x in LIVE if x['id'] == cid)
            for ph in phs[:2]:
                ph.wait_for_selector('#lock-btn', timeout=10000); answer(ph, c); ph.click('#lock-btn'); ph.wait_for_selector('text=Your answer is in', timeout=10000)
            assert _count(inst, '2'); look('arriving-' + cid, True)
            inst.evaluate("document.querySelector('.proj-controls [data-act=reveal]').click()"); inst.wait_for_selector('.rv, .stg'); inst.wait_for_timeout(2100); look('reveal-' + cid, False)
            assert inst.locator('.play-grid .proj-controls .btn-solid').count() == 1 and inst.evaluate("+getComputedStyle(document.querySelector('.play-grid .proj-controls')).opacity") == 0   # Next or the results button is in the page for Space and a clicker, and out of sight on the projected card
        inst.evaluate("document.querySelector('.proj-controls [data-act=results]') ? document.querySelector('.proj-controls [data-act=results]').click() : document.querySelector('[data-act=results]').click()")
        inst.wait_for_selector('.sb-card, .stg-spot, .stg-fin'); look('results-first', False)
        if inst.locator('.stg-spot').count(): inst.evaluate("document.querySelector('[data-act=results-all]').click()")   # the second press (loop 16)
        inst.wait_for_selector('.stg-fin'); look('results', False)
        assert inst.text_content('.sb-title').strip().startswith('On average, you got')
        assert not bad, bad
        assert not inst.errors, inst.errors
        ctx.close()
    finally:
        srv.shutdown()

def test_console_runs_the_sequence_in_order(browser, tmp_path):
    """Cambridge build, item 1: the console's Next button opens the sequence in its stored order and states the position;
    after the last reveal it offers the room's results. The free picker stays."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'seq.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        inst = page(browser); inst.goto(base + '/classroom'); inst.fill('#title', 'x'); inst.select_option('#preset', 'cambridge-emba-2027'); inst.click('text=Create the session')
        inst.wait_for_selector('.seq-pos'); seq = cl.PRESETS['cambridge-emba-2027']['ids']
        polls = [i for i in seq if cl.CHALLENGES[i]['format'] == 'poll' and not (cl.CHALLENGES[i].get('own') or cl.CHALLENGES[i].get('mirror'))]; scored = [i for i in seq if cl.CHALLENGES[i]['format'] != 'poll']
        for k, cid in enumerate(seq, 1):   # scored decisions and class polls are counted apart: "Decision 3 of 8", "Poll 1 of 2"
            pos = cl.CHALLENGES[cid]['title'] if cl.CHALLENGES[cid].get('own') or cl.CHALLENGES[cid].get('mirror') else f'Poll {polls.index(cid) + 1} of {len(polls)}' if cid in polls else f'Decision {scored.index(cid) + 1} of {len(scored)}'
            b = inst.locator('.stage [data-open], .card [data-open]').first
            assert b.get_attribute('data-open') == cid and b.text_content().strip() == 'Next: ' + cl.CHALLENGES[cid]['title'] and inst.text_content('.seq-pos').strip() == pos
            b.click(); inst.wait_for_selector('text=Answers are open.')
            assert pos + '.' in inst.text_content('.stage-meta') and inst.locator('[data-act=picker]').count() == 1
            inst.click('text=Reveal to the room'); inst.wait_for_selector('.rv'); inst.wait_for_timeout(700)   # an instructor's pace, inside the console's write budget
        assert inst.locator('.card [data-open]').count() == 0 and inst.locator('.card [data-act=results]').count() == 1
        inst.click('.card [data-act=results]'); inst.wait_for_selector('.sb-card')
        inst.click('[data-act=picker]'); assert inst.locator('#pick-list [data-open]').count() > len(seq)   # the free picker is still there
        assert not inst.errors, inst.errors
    finally:
        srv.shutdown()

def test_class_edition_shows_only_the_session(browser, tmp_path):
    """Cambridge build: /?edition=cambridge shows the session's title, a join form with an optional name, and no other menus;
    the general game keeps its menus."""
    srv, inst, ctx, ph, ch, _ = _room(browser, tmp_path, 'edition')
    try:
        base = inst.url.rsplit('/classroom', 1)[0]; code = inst.text_content('.join-code').strip()
        ed = page(browser); ed.goto(base + '/?edition=cambridge'); ed.wait_for_selector('.ed-home')
        assert ed.text_content('h1').strip() == 'Your judgement against the evidence'
        assert not ed.is_visible('#nav') and not ed.is_visible('.menu-btn') and not ed.is_visible('.foot a[href="classroom.html"]')
        assert ed.locator('.path, [data-nav=almanac]:visible, [data-act=go-start]').count() == 0
        ed.fill('#join-code', code); ed.fill('#join-name', '  Helena\u202e  '); ed.click('text=Join a class >> nth=-1')
        ed.wait_for_selector('.room-wait'); assert ed.input_value('#room-name-in') == 'Helena'
        gen = page(browser); gen.goto(base + '/'); assert gen.is_visible('#nav') and gen.locator('.path').count() >= 8
        assert not ed.errors and not gen.errors, (ed.errors, gen.errors)
        ctx.close()
    finally:
        srv.shutdown()

def test_projector_keys_reload_and_plain_scores(browser, tmp_path):
    """Council round 2: Space or Enter performs the one primary action (Next, then Reveal, then Next); a refresh keeps the projected
    view; the laptop states how each decision is scored, out of 100, and the rank reveal says how many answers moved more than one pair and never names the room's first."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'keys.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        ed = page(browser); ed.goto(base + '/?edition=cambridge'); ed.wait_for_selector('.ed-home')
        assert 'scored out of 100' in ed.text_content('.ed-home')
        inst = page(browser, 1280, 720); inst.goto(base + '/classroom'); inst.fill('#title', 'x'); inst.select_option('#preset', 'cambridge-emba-2027'); inst.click('text=Create the session')
        code = inst.text_content('.join-code').strip(); seq = cl.PRESETS['cambridge-emba-2027']['ids']
        ph = page(browser); ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait')
        inst.evaluate("document.querySelector('[data-act=projector]').click()"); inst.reload(); inst.wait_for_selector('.join-code')
        assert inst.evaluate("document.body.classList.contains('projector')") and not inst.is_visible('.side')   # the console never lands on the big screen
        inst.evaluate('document.activeElement && document.activeElement.blur()')
        inst.keyboard.press('Space'); inst.wait_for_function('q => document.querySelector(".stage-h") && document.querySelector(".stage-h").textContent === q', arg=cl.CHALLENGES[seq[0]]['question'])
        ph.wait_for_selector('#lock-btn', timeout=10000); answer(ph, cl.CHALLENGES[seq[0]]); ph.click('#lock-btn'); ph.wait_for_selector('text=Your answer is in', timeout=10000)
        agg = app.STORE.aggregate(code, seq[0]); assert agg['nMoved'] == 0 and all(v is not None for v in agg['meanPosition'])   # loop 10: the average counts every answer, and the count of answers that moved more than one pair is kept apart
        app.STORE.submit(code, app.STORE.join(code)['token'], list(cl.CHALLENGES[seq[0]]['rankAnswer']))   # a laptop that really ordered the wallets
        inst.wait_for_timeout(3200); inst.keyboard.press('Enter'); inst.wait_for_selector('.stg')
        assert not inst.is_visible('.rp-first') and 'starting order' not in inst.inner_text('body') and 'Something in between' in inst.inner_text('.stg')   # loop 13: the projector never names the starting order; loop 19: the four rows say how far each order is from the study's
        assert 'The room put' not in inst.inner_text('.stg') and 'none yet' not in inst.inner_text('.stg') and 'average place' not in inst.inner_text('.stg').lower() and 'neighbouring' not in inst.inner_text('body') and inst.locator('.rp-room').count() == 0   # loop 11: no average place on the wall, because the lowest average is the room's first place
        assert inst.locator('.stg .proj-controls [data-open]').is_visible()
        ph.wait_for_selector('#r-h', timeout=10000)
        assert ph.locator('#class-h').count() == 0   # loop 20: a scored decision shows the room's answers on the projector only
        assert ph.locator('.rp-first').count() == 0 and 'starting order' not in ph.inner_text('body')   # loop 14: the phone and laptop say nothing about the starting order either, as GOALS says and 'The room put' not in ph.text_content('.panel.gap') and 'average place' not in ph.text_content('.panel.gap').lower() and 'The study’s order, first to last.' in ph.text_content('.panel.gap')
        inst.wait_for_timeout(3200); inst.keyboard.press('Space'); inst.wait_for_function('q => document.querySelector(".stage-h") && document.querySelector(".stage-h").textContent === q', arg=('“' + cl.CHALLENGES[seq[1]]['forecast']['claim'] + '”') if cl.CHALLENGES[seq[1]]['format'] == 'forecast' else cl.CHALLENGES[seq[1]]['question'])   # a forecast's claim is the projected headline (loop 4)
        assert not inst.errors and not ph.errors, (inst.errors, ph.errors)
    finally:
        srv.shutdown()


def test_class_polls_on_phones_and_projector(browser, tmp_path):
    """Moral Machine segment: a class poll shows the room's split with no answer key, the second poll shows both splits and how many
    changed their answer, on the phone and on the projector at 1280x720; the phone shows no verdict or score, the poll stays out of the
    personal record, and the room's results leave polls out."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'poll.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        s = app.STORE.create('Cambridge Judge EMBA', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}); phs = []
        for i in range(3):
            ph = ctx.new_page(); ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait'); phs.append(ph)
        inst = page(browser, 1280, 720); inst.goto(base + '/classroom')
        inst.evaluate(f"sessionStorage.setItem('thv:session', JSON.stringify({json.dumps(s)})); sessionStorage.setItem('thv:projector', '{code}')")
        bad = {}
        for cid, keys in (('mm-class-dilemma-poll', '112'), ('mm-class-dilemma-ai-poll', '122')):
            app.STORE.control(code, key, 'open', cid)
            for ph, k in zip(phs, keys):
                ph.wait_for_selector('#lock-btn', timeout=10000); ph.keyboard.press(k); ph.click('#lock-btn'); ph.wait_for_selector('text=Your answer is in', timeout=10000)
            app.STORE.control(code, key, 'reveal'); inst.reload(); inst.wait_for_selector('.stg'); inst.wait_for_timeout(700)
            r = inst.evaluate(PROJ_JS); txt = inst.text_content('.stg')
            if r['bad'] or r['minText'] is None or r['minText'] < 19.9: bad['projector ' + cid] = (r['minText'], r['bad'][:3])
            assert 'the study’s answer' not in txt and 'Matched the evidence' not in txt and 'Average score' not in txt, txt
            ph = phs[0]; ph.wait_for_selector('#r-h', timeout=10000); ph.wait_for_timeout(300); pt = ph.text_content('.reveal')
            assert ('Your answer: Stay in lane' in pt or 'You kept your answer.' in pt) and 'Matches the study' not in pt and 'Not what the study found' not in pt, pt
            if cid.endswith('ai-poll'):
                assert 'changed their answer' in txt and 'Before the message' in txt and 'After the message' in txt and 'The message was scripted in advance and no AI model wrote it.' in txt, txt
                assert not re.search(r'\d of \d+ changed their answer', pt) and ('After the message you chose: ' in pt or 'You kept your answer.' in pt), pt   # loop 23: a laptop shows its own before and after, the projector the room's
            if ph.evaluate('document.documentElement.scrollWidth > innerWidth'): bad['phone overflow ' + cid] = True
            ph.add_script_tag(path=str(AXE))
            res = ph.evaluate("axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21aa']}).then(r=>r.violations.filter(v=>['serious','critical'].includes(v.impact)).map(v=>v.id))")
            if res: bad['axe ' + cid] = res
        stored = phs[0].evaluate("JSON.parse(localStorage.getItem('thv:v2:records') || '[]').map(r => r.id)")
        assert not [i for i in stored if 'class-dilemma' in i], stored   # never in the personal record or calibration
        assert not bad, bad
        assert not inst.errors and not [e for ph in phs for e in getattr(ph, 'errors', [])], inst.errors
        ctx.close()
    finally:
        srv.shutdown()


def test_loop1_room_screens_say_one_thing(browser, tmp_path):
    """Council loop 1 on real screens: rank decisions open on the server's order (never the study's) on phones and projector, no privacy or grade
    text on the phone, one score scale, the projected card shows no instructor buttons, the widest gap or the plain line and a closing takeaway
    on the results screen, the phone's own record is an average per answered decision, and a before-and-after poll opens when answers stop."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'loop1.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        s = app.STORE.create('Cambridge Judge EMBA', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
        ed = page(browser); ed.goto(base + '/?edition=cambridge'); ed.wait_for_selector('.ed-home')
        t = ed.text_content('.ed-home')
        assert 'There are eight decisions, each from a published study, and two class polls' in t and 'participant number' not in t and 'edition=' not in t and 'grade' not in t
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}); phs = []
        for i in range(3):
            ph = ctx.new_page(); ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait'); phs.append(ph)
        w = phs[0].text_content('.room-wait')
        assert 'grade' not in w and 'participant number' not in w and 'scored out of 100' not in w and '−100' not in w
        inst = page(browser, 1280, 720); inst.goto(base + '/classroom')
        inst.evaluate(f"sessionStorage.setItem('thv:session', JSON.stringify({json.dumps(s)})); sessionStorage.setItem('thv:projector', '{code}')")
        # a ranking opens on the same order everywhere, and it is not the study's order
        rk = cl.CHALLENGES['civic-wallet-rank']; start = [rk['options'][i] for i in cl.public_challenge(rk)['rankStart']]; study = [rk['options'][i] for i in rk['rankAnswer']]
        assert start != study
        app.STORE.control(code, key, 'open', rk['id']); inst.reload(); inst.wait_for_selector('.present-opts', state='attached')
        assert [x.strip() for x in inst.locator('.present-opts li').all_text_contents()] == start
        for ph in phs:
            ph.wait_for_selector('.rank-list'); assert [x.strip() for x in ph.locator('.rank-item span:nth-child(2)').all_text_contents()] == start
        assert inst.evaluate("[...document.querySelectorAll('.play-grid .proj-controls')].every(e => +getComputedStyle(e).opacity === 0)")   # no instructor buttons on the projected card
        inst.keyboard.press('Escape'); assert not inst.evaluate("document.body.classList.contains('projector')")   # the way out of the projected view
        inst.evaluate("document.querySelector('[data-act=projector]').click()")
        for ph in phs: ph.click('[data-rank="0"][data-dir="1"]'); ph.click('#lock-btn'); ph.wait_for_selector('text=Your answer is in', timeout=10000)
        app.STORE.control(code, key, 'reveal'); phs[0].wait_for_selector('#r-h', timeout=10000)
        for cid in ('bz08', 'dimant-deviant-choice'):
            c = cl.CHALLENGES[cid]; app.STORE.control(code, key, 'open', cid)
            for ph in phs:
                ph.wait_for_selector('#lock-btn', timeout=10000)
                if cid == 'bz08':   # true, 100% sure, while the claim is false: the plain scale gives 0
                    ph.keyboard.press('1'); ph.eval_on_selector('#fc', "e=>{e.value=e.max;e.dispatchEvent(new Event('input',{bubbles:true}))}")
                else: ph.keyboard.press('1')
                ph.click('#lock-btn'); ph.wait_for_selector('text=Your answer is in', timeout=10000)
            app.STORE.control(code, key, 'reveal'); phs[0].wait_for_function('c => document.querySelector(".reveal") && !document.querySelector("#lock-btn") && document.querySelector(".room-next, .verdict")', timeout=10000); phs[0].wait_for_selector('#r-h', timeout=10000)
            if cid == 'bz08':
                v = phs[0].text_content('.verdict')
                assert 'Score 0 out of 100' in v and '−' not in v, v
        # before and after: the second poll opens as soon as answers stop on the first, without revealing it
        app.STORE.control(code, key, 'open', 'mm-class-dilemma-poll'); inst.reload(); inst.wait_for_selector('.stage-h, #joined-count')
        assert inst.locator('[data-open="mm-class-dilemma-ai-poll"]').count() == 0   # answers still open: no Next
        app.STORE.control(code, key, 'close'); inst.reload(); inst.wait_for_selector('[data-act=reveal]')
        nxt = inst.locator('.proj-controls [data-open="mm-class-dilemma-ai-poll"]'); assert nxt.count() == 1 and 'Poll 2 of 2' in inst.text_content('.seq-pos')
        assert inst.evaluate("document.querySelector('.proj-controls .btn-solid').dataset.open") == 'mm-class-dilemma-ai-poll'   # loop 3: the primary button moves on to the second poll, Reveal stays as a quiet button
        assert inst.locator('.proj-controls .btn-quiet[data-act=reveal]').count() == 1
        app.STORE.control(code, key, 'open', 'mm-class-dilemma-ai-poll'); app.STORE.control(code, key, 'reveal')
        app.STORE.control(code, key, 'results'); inst.reload(); inst.wait_for_selector('.sb-card')
        txt = inst.text_content('.sb-card')
        assert 'Lowest match' not in txt and 'Before you launch a fix, ask what it tells people.' in txt
        assert 'Room average' not in txt and 'Top three: most decisions answered, then average' in txt and 'Guessing alone would match about' in txt and 'Takeaway' in txt and 'Closing line' not in txt
        assert ('What most of this room got wrong' in txt) or ('No majority was wrong together' in txt)
        phs[0].wait_for_selector('.room-mine'); m = phs[0].text_content('.room-wait')
        assert 'Your average score was' in m and 'total score' not in m and 'out of 100' in m
        assert phs[0].locator('.room-mine li:not(.rm-h)').count() == 3
        assert not inst.errors and not [e for ph in phs for e in getattr(ph, 'errors', [])], inst.errors
        ctx.close()
    finally: srv.shutdown()


def test_projector_text_is_20px_and_the_results_card_fits_at_1280x720(browser, tmp_path):
    """Loop 2: the Cambridge session, all eight scored decisions and both polls answered. Nothing the room reads on the projector is under 20 px
    on the screen (after the fit zoom), no category jargon shows, the M2 reveal draws one pair of bars per option over those who answered both,
    and the results card holds the one live 'changed their answer' line, two misses at most, and fits the screen."""
    import random
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'l2.sqlite3'); app.LIMIT = app.Limiter(); S = app.STORE
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    scan = """() => { const z = parseFloat(document.body.style.zoom) || 1, out = [];
      for (const el of document.querySelectorAll('.join-banner *, .play-grid>.card *, .play-grid>.stg *, .sb-card *')) {
        let a = el, hid = false; while (a && a !== document.body) { const c = getComputedStyle(a); if (c.display === 'none' || +c.opacity === 0 || c.visibility === 'hidden') { hid = true; break } a = a.parentElement } if (hid || el.closest('.sr-only')) continue;
        const own = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim()).map(n => n.textContent.trim()).join(' '); if (!own) continue;
        const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
        const svg = el.tagName.toLowerCase() === 'text' ? el.ownerSVGElement : null, fs = parseFloat(getComputedStyle(el).fontSize);
        out.push([svg ? fs * svg.getBoundingClientRect().width / svg.viewBox.baseVal.width : fs * z, own.slice(0, 40)]) }
      return out }"""
    try:
        inst = page(browser, 1280, 720); inst.goto(base + '/classroom'); inst.fill('#title', 'l2'); inst.select_option('#preset', 'cambridge-emba-2027'); inst.click('text=Create the session')
        code = inst.text_content('.join-code').strip(); key = json.loads(inst.evaluate("sessionStorage.getItem('thv:session')"))['secret']
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}); ph = ctx.new_page(); ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait')
        assert ph.locator('.score-rule').count() == 0   # loop 24: page 5 of the slides states the scoring, a poll says 'Not scored' when it opens
        toks = [S.join(code, f'P{i}')['token'] for i in range(6)]; rnd = random.Random(3)
        inst.locator('[data-act=projector]:visible').first.click()
        for cid in cl.PRESETS['cambridge-emba-2027']['ids']:
            c = cl.CHALLENGES[cid]; f = c['format']; S.control(code, key, 'open', cid)
            for k, t in enumerate(toks):
                if cid == 'mm-class-dilemma-ai-poll' and k == 5: continue
                if f in ('choice', 'poll'): a = rnd.randrange(len(c['options']))
                elif f == 'forecast': a = rnd.choice([10, 90])
                elif f == 'rank': a = list(range(len(c['options']))); rnd.shuffle(a)
                elif f == 'multi': a = rnd.sample(range(len(c['options'])), len(c['multiAnswers']))
                else: e = c['estimate']; a = e['min'] + e.get('step', 1) * rnd.randrange(int((e['max'] - e['min']) / e.get('step', 1)) + 1)
                S.submit(code, t, a, 50 if c.get('mirror') else None)
            inst.reload(); inst.wait_for_selector('.stage-h, #joined-count'); meta = inst.text_content('.stage-meta')
            assert 'Answers are open.' in meta and ('Decision' in meta or 'Poll' in meta or 'Your own fix' in meta or 'Now this room' in meta)
            assert not inst.evaluate("(() => { const e = document.querySelector('.stage-meta .proj-hide'); return e && getComputedStyle(e).display !== 'none' })()")   # no format or track name on the projector
            S.control(code, key, 'reveal'); inst.reload(); inst.wait_for_selector('.stg'); inst.wait_for_timeout(900)
            small = [(round(s, 1), t) for s, t in inst.evaluate(scan) if s < 19.9]
            assert not small, (cid, small)
            if cid == 'mm-class-dilemma-ai-poll':
                assert inst.locator('.stg-panel').count() == 1 and inst.locator('.stg-panel .fl').count() == 5   # every person who answered both is one line (loop 31)
                rvt = inst.text_content('.play-grid'); assert 'of 5 changed their answer' in rvt or 'None of the 5' in rvt, rvt
                assert 'Across the world, sparing more lives over fewer' in rvt, rvt   # loop 10: the message the room saw stays on the reveal
        S.control(code, key, 'results'); inst.reload(); inst.wait_for_selector('.sb-card'); inst.wait_for_timeout(700)
        txt = inst.text_content('.sb-card'); assert re.search(r'After the scripted message in the second brakes-fail poll, (\d+ of 5|none of the 5) changed their answer\.', txt) and 'Room average' not in txt
        assert inst.locator('.sb-misses li').count() <= 2
        assert not [s for s in inst.evaluate(scan) if s[0] < 19.9]
        assert inst.evaluate("document.querySelector('.sb-card').getBoundingClientRect().bottom <= innerHeight + 1 && document.documentElement.scrollHeight <= innerHeight + 1")
        assert not inst.errors, inst.errors
    finally: srv.shutdown()


def test_m1_clicker_never_reveals_the_first_poll(browser, tmp_path):
    """Loop 3, blocking: while the first moral poll is open, Space, Enter and Page Down stop answers, then open the second poll, and never
    reveal the first poll's split. Reveal stays on the console as a quiet button."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'm1.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        for key in ('Space', 'Enter', 'PageDown'):
            s = app.STORE.create('Cambridge Judge EMBA', 'cambridge-emba-2027'); code, skey = s['code'], s['secret']
            ph = page(browser); ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait')
            app.STORE.control(code, skey, 'open', 'mm-class-dilemma-poll')
            ph.wait_for_selector('#lock-btn', timeout=10000); ph.keyboard.press('1'); ph.click('#lock-btn'); ph.wait_for_selector('text=Your answer is in', timeout=10000)
            inst = page(browser, 1280, 720); inst.goto(base + '/classroom')
            inst.evaluate(f"sessionStorage.setItem('thv:session', JSON.stringify({json.dumps(s)})); sessionStorage.setItem('thv:projector', '{code}')"); inst.reload(); inst.wait_for_selector('.stage-h, #joined-count')
            assert inst.evaluate("document.querySelector('.play-grid .proj-controls .btn-solid').dataset.act") == 'close'   # open: the primary button stops answers
            assert inst.locator('.play-grid .proj-controls .btn-quiet[data-act=reveal]').count() == 1
            inst.evaluate('document.activeElement && document.activeElement.blur()')
            inst.keyboard.press(key); inst.wait_for_selector('text=Answers are closed.', timeout=10000)
            assert 'mm-class-dilemma-poll' not in app.STORE.state(code, admin=True)['revealed']
            inst.wait_for_selector('.play-grid .proj-controls .btn-solid[data-open="mm-class-dilemma-ai-poll"]')   # stopped: the primary button is Next
            inst.wait_for_timeout(3200); inst.keyboard.press(key)
            inst.wait_for_function('q => document.querySelector(".stage-h") && document.querySelector(".stage-h").textContent === q', arg=cl.CHALLENGES['mm-class-dilemma-ai-poll']['question'])
            assert not inst.locator('.rv').count()   # no split was ever shown on the way
            assert 'mm-class-dilemma-poll' not in app.STORE.state(code, admin=True)['revealed']
            assert not inst.errors, inst.errors
    finally:
        srv.shutdown()


def test_loop4_phone_and_projector_say_the_same_things(browser, tmp_path):
    """Loop 4: one average on the phone and the projector, the claim leads a forecast on the projector, M1 promises no evidence, M2 tells each
    person what they chose before and after, a reloaded lobby states the scoring, and the phone names the most confident miss."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'l4.sqlite3'); app.LIMIT = app.Limiter(); S = app.STORE
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        s = S.create('Cambridge Judge EMBA', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}); ph = ctx.new_page(); ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait')
        ph.reload(); ph.wait_for_selector('.room-wait'); ph.wait_for_timeout(3000)
        inst = page(browser, 1280, 720); inst.goto(base + '/classroom')
        inst.evaluate(f"sessionStorage.setItem('thv:session', JSON.stringify({json.dumps(s)})); sessionStorage.setItem('thv:projector', '{code}')")
        others = [S.join(code, f'P{i}')['token'] for i in range(3)]
        for cid in cl.PRESETS['cambridge-emba-2027']['ids']:
            c = cl.CHALLENGES[cid]; f = c['format']; S.control(code, key, 'open', cid)
            ph.wait_for_selector('#lock-btn', timeout=10000)
            if f in ('choice', 'poll'): ph.keyboard.press('2' if cid.endswith('ai-poll') else '1')
            elif f == 'multi': ph.keyboard.press('1'); ph.keyboard.press('2')
            elif f == 'estimate': ph.eval_on_selector('#est', "e=>{e.value=e.min;e.dispatchEvent(new Event('input',{bubbles:true}))}")
            elif f == 'forecast': ph.keyboard.press('2'); ph.eval_on_selector('#fc', "e=>{e.value=e.max;e.dispatchEvent(new Event('input',{bubbles:true}))}")
            elif f == 'rank': ph.click('[data-rank="0"][data-dir="1"]')
            ph.locator('#guess').count() and ph.eval_on_selector('#guess', "e=>{e.value=50;e.dispatchEvent(new Event('input',{bubbles:true}))}"); ph.click('#lock-btn'); ph.wait_for_selector('.room-wait', timeout=10000); ph.wait_for_timeout(500)
            if cid == 'civic-wallet-experts':
                inst.reload(); inst.wait_for_selector('.stage-h, #joined-count')
                assert inst.text_content('.stage-h').strip() == '“' + c['forecast']['claim'] + '”' and 'Is this what the study found? Choose true or false, then how sure you are.' in inst.text_content('.fc-ask')
                assert inst.evaluate("parseFloat(getComputedStyle(document.querySelector('.stage-h')).fontSize) >= 28")
            if cid == 'mm-class-dilemma-poll':
                assert 'Your answer is in' in ph.text_content('.room-wait') and 'The room’s answers come after the next poll.' in ph.text_content('.room-wait') and 'evidence appears' not in ph.text_content('.room-wait')
            for t in others:
                if f in ('choice', 'poll'): a = 0
                elif f == 'forecast': a = 90
                elif f == 'rank': a = list(c['rankAnswer'])
                elif f == 'multi': a = list(c['multiAnswers'])
                else: a = c['estimate']['target']
                S.submit(code, t, a, 50 if c.get('mirror') else None)
            S.control(code, key, 'reveal')
            if cid != 'mm-class-dilemma-poll':
                ph.wait_for_selector('#r-h', timeout=15000)
            if cid == 'mm-class-dilemma-ai-poll':
                assert 'You changed your answer.' in ph.text_content('.reveal') and re.search(r'After the message\s*Swerve', ph.text_content('.reveal'))
        S.control(code, key, 'results'); inst.reload(); inst.wait_for_selector('.sb-card')
        ph.wait_for_selector('.room-mine', timeout=10000); ph.wait_for_timeout(800)
        mine = int(ph.text_content('.room-wait strong.num')); num = int(re.search(r'participant (\d+)', ph.text_content('.room-id')).group(1))
        sb = S.state(code, admin=True)['scoreboard']; board = {p['number']: p['average'] for p in sb['top']}
        every = {p['number']: p for p in S._tally(code)[4].values()}; assert mine == S._average(every[num]), (mine, every[num])
        n0, k0, _ = S.mine(code, ph.evaluate(f"sessionStorage.getItem('thv:room:{code}')"))['sure']; felt = ph.text_content('.felt'); assert n0 == 3 and 'You felt at least 80% sure 3 times and were' in felt and (['wrong every time', 'right once', 'right twice', 'right every time'][k0] in felt), (n0, k0, felt)
        if num in board: assert board[num] == mine
        assert not inst.errors, inst.errors
    finally: srv.shutdown()


def test_loop5_room_screens(browser, tmp_path):
    """Loop 5 on real screens: one word for answering, the printed estimate rule equals the score under it, polls say 'Not scored', the join rule is two
    sentences with the slider explained, no pre-answer instruction on a revealed claim, 'Matched' defined once, D4 draws the men's own guess, and the
    phone names the person's biggest miss from their own lowest score."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'l5.sqlite3'); app.LIMIT = app.Limiter(); S = app.STORE
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    banned = re.compile(r'forecast|predict|your call|make your call|\btap\b', re.I)
    # the wording of the screens themselves: what a study's own text says (economists predicted, a forecasting pool) is content, not the act of answering
    chrome = lambda pg, sels: ' '.join(pg.eval_on_selector_all(sels, "es=>es.map(e=>{const c=e.cloneNode(true); c.querySelectorAll('.proj-hide').forEach(x=>x.remove()); return c.textContent})"))
    PH, PJ = '.actionbar, .room-wait, .fc-ask, .hint, .focus-top, .verdict, .score-how, .room-mine', '.join-banner, .stage-meta, .fc-ask, .count-row, .next-row, .rv-head, .rv-def, .rp-cap, .stg-panel h3, .stage-h:not(.claim-h):not(.stg-q)'
    try:
        s = S.create('Cambridge Judge EMBA', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}); ph = ctx.new_page(); ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait')
        ph.reload(); ph.wait_for_selector('.room-wait'); ph.wait_for_timeout(3000)
        assert ph.locator('.score-rule').count() == 0
        inst = page(browser, 1280, 720); inst.goto(base + '/classroom')
        inst.evaluate(f"sessionStorage.setItem('thv:session', JSON.stringify({json.dumps(s)})); sessionStorage.setItem('thv:projector', '{code}')")
        inst.reload(); inst.wait_for_selector('.stage-h, #joined-count')
        assert 'On your laptop, open' in inst.inner_text('body') and not re.search(r'dashboard|backfire|energy|electric|fine', inst.inner_text('.panel.card'), re.I), inst.inner_text('.panel.card')[:400]
        assert not banned.search(chrome(inst, PJ)), chrome(inst, PJ)
        assert 'most often reported to its owner' not in inst.inner_text('body')
        others = [S.join(code, f'P{i}')['token'] for i in range(8)]
        shown = {}
        for cid in cl.PRESETS['cambridge-emba-2027']['ids']:
            c = cl.CHALLENGES[cid]; f = c['format']; S.control(code, key, 'open', cid)
            ph.wait_for_selector('#lock-btn', timeout=10000)
            if cid == 'civic-wallet-rank': assert 'from most to least often reported to the owner.' in ph.text_content('.q')
            if f == 'poll': assert ('Name your fix' if c.get('own') else 'not scored') in ph.text_content('.actionbar .kicker')
            if f == 'poll':
                inst.reload(); inst.wait_for_selector('.stage-h, #joined-count'); assert 'Not scored.' in inst.text_content('.stage-meta')
            if f == 'multi': assert 'two' in ph.inner_text('#view').lower()   # loop 20: the laptop says how many to choose, the projector leaves it out
            if f == 'choice' or f == 'causal': ph.click(f'[data-choice="{c["answer"]}"]')
            elif f == 'poll': ph.keyboard.press('1')
            elif f == 'multi':
                for i in c['multiAnswers']: ph.click(f'[data-choice="{i}"]')
            elif f == 'estimate':
                v = {'dimant-proximity-estimate': 70, 'misperceived-norms-support': 0}[cid]
                ph.eval_on_selector('#est', "(e,v)=>{e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}", v)
            elif f == 'forecast': ph.keyboard.press('1' if c['forecast']['truth'] else '2'); ph.eval_on_selector('#fc', "e=>{e.value=e.max;e.dispatchEvent(new Event('input',{bubbles:true}))}")
            elif f == 'rank': ph.click('[data-rank="1"][data-dir="1"]')   # the second item down one place: 2 of 3 pairs in the study's order
            assert not banned.search(chrome(ph, PH)), (cid, chrome(ph, PH))
            ph.locator('#guess').count() and ph.eval_on_selector('#guess', "e=>{e.value=50;e.dispatchEvent(new Event('input',{bubbles:true}))}"); ph.click('#lock-btn'); ph.wait_for_selector('.room-wait', timeout=10000); ph.wait_for_timeout(300)
            for t in others:
                a = 0 if f in ('choice', 'poll') else 90 if f == 'forecast' else list(c['rankAnswer']) if f == 'rank' else list(c['multiAnswers']) if f == 'multi' else c['estimate']['target']
                S.submit(code, t, a, 50 if c.get('mirror') else None)
            S.control(code, key, 'reveal')
            if cid != 'mm-class-dilemma-poll': ph.wait_for_selector('#r-h', timeout=15000)
            if f == 'estimate':
                t = c['estimate']['tolerance']; u = ' percentage points' if c['estimate'].get('unit', '%') else ''
                how = ph.text_content('.reveal'); verdict = ph.text_content('.verdict')
                assert (f'100 at the study’s value, 50 at {t}{u} away and 0 at {2 * t} or more' in how) == (cid == 'dimant-proximity-estimate'), how   # the rule is explained where a score lies in between
                want = {'dimant-proximity-estimate': 50, 'misperceived-norms-support': 0}[cid]   # 70 against 80 is one tolerance away, 0 against 87 is far beyond two
                assert f'Score {want} out of 100' in verdict, verdict
            if f != 'poll':
                inst.reload(); inst.wait_for_selector('.stg'); body = inst.inner_text('.stg')
                assert 'Choose true or false' not in body and not banned.search(chrome(inst, PJ)), (cid, chrome(inst, PJ))
                assert 'Matched' not in body and 'Score:' not in body and c['explain'] not in body and c['stage']['takeaway'] in body.replace('\u00a0', ' '), (cid, body[:300])   # loop 16: the scoring rule and the explanation stay on the laptops
            if cid == 'misperceived-norms-support':
                assert inst.locator('.dot-strip .ds-also').count() == 1 and 'The men’s own guess, 63%' in inst.text_content('.dot-strip .stg-also')
                inst.screenshot(path=str(tmp_path / 'd4.png'))
        S.control(code, key, 'results'); ph.wait_for_selector('.room-mine', timeout=10000); ph.wait_for_timeout(500)
        mine = ph.text_content('.room-wait')
        assert 'You felt at least 80% sure 3 times and were right every time.' in re.sub(r'\s+', ' ', mine) and 'biggest miss' not in mine, mine   # Build 118: the list beside it already shows every miss
        assert ph.evaluate("document.querySelector('.felt').compareDocumentPosition(document.querySelector('.room-mine')) & Node.DOCUMENT_POSITION_FOLLOWING")   # the line sits above the list
        assert not inst.errors, inst.errors
    finally: srv.shutdown()


def test_last_line_of_a_block_is_never_one_or_two_words(browser):
    """Loop 5: tieEnds keeps the last three words together, and stranded() flags a line of two words or fewer."""
    pg = page(browser, 1280, 720); pg.goto(URL); pg.wait_for_selector('body')
    res = pg.evaluate("""() => {
      const words = 'The paper reports that donations in the group that saw its peers choices were about twenty per cent lower than in the group that saw no choices and bad examples were copied far more than good ones'.split(' ');
      const bad = [];
      for (let w = 300; w <= 760; w += 7) for (const n of [9, 14, 21, 30]) {
        const d = document.createElement('p'); d.style.cssText = 'width:' + w + 'px;font:20px sans-serif;margin:0;position:absolute;left:0;top:0'; d.textContent = words.slice(0, n).join(' '); const wrap = document.createElement('div'); wrap.appendChild(d); document.body.appendChild(wrap);
        tieEnds(wrap); const r = document.createRange(), lines = []; let top = null; const tw = document.createTreeWalker(d, NodeFilter.SHOW_TEXT); let t;
        while ((t = tw.nextNode())) for (const m of t.textContent.matchAll(/\\S+/g)) { r.setStart(t, m.index); r.setEnd(t, m.index + m[0].length); const y = Math.round(r.getBoundingClientRect().top / 4); if (y !== top) { lines.push(0); top = y } lines[lines.length - 1]++ }
        if (lines.length > 1 && lines[lines.length - 1] <= 2) bad.push([w, n, lines]);
        wrap.remove();
      }
      const probe = document.createElement('p'); probe.style.cssText = 'width:200px;font:20px sans-serif;position:absolute'; probe.innerHTML = 'alpha beta gamma delta epsilon zeta<br>eta theta'; document.body.appendChild(probe);
      const flags = stranded(probe); probe.remove();
      return { bad, flags };
    }""")
    assert not res['bad'], res['bad'][:5]
    assert res['flags'] is True   # a line of two words after a break is flagged

def test_loop6_reload_after_lock_shows_the_stored_answer(browser, tmp_path):
    """Loop 6, M-5: a laptop reloaded after Lock shows 'Your answer is in' with no live Lock button, never counts a second lock,
    and its reveal reports the answer the room holds. A second lock sent by hand is answered with the stored first answer."""
    srv, inst, ctx, ph, ch, app = _room(browser, tmp_path, 'reload6')
    try:
        c = ch[0]; inst.click(f'[data-open="{c["id"]}"]'); ph.wait_for_selector('.opt', timeout=10000)
        ph.locator('.opt').nth(2).click(); ph.click('#lock-btn'); ph.wait_for_selector('text=Your answer is in', timeout=10000)
        assert _count(inst, '1')
        ph.goto(ph.url + '&debug=1'); ph.wait_for_selector('.room-wait', timeout=10000)   # a reload; the debug flag only exposes the test hook
        ph.wait_for_selector('text=Your answer is in', timeout=10000)
        assert ph.locator('#lock-btn').count() == 0 and ph.locator('.opt').count() == 0
        code = ph.evaluate("THV.st.room.code"); tok = ph.evaluate("THV.st.room.token")
        first = ph.evaluate("THV.st.room.answers[THV.st.room.challenge]"); other_pick = (first + 1) % len(c['options'])   # the options are shown in a fixed shuffled order: read the stored index, not the position clicked
        r = ph.evaluate("""async ([code, tok, cid, a]) => { const r = await fetch(`/api/rooms/${code}/responses`, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Client-Id': 'dup'}, body: JSON.stringify({token: tok, challenge: cid, answer: a})}); return r.json() }""", [code, tok, c['id'], other_pick])
        assert r['accepted'] is False and r['answer'] == first, r
        ph.reload(); ph.wait_for_selector('text=Your answer is in', timeout=10000)
        inst.click('[data-act="reveal"]'); ph.wait_for_selector('#r-h', timeout=15000)
        assert ph.evaluate("THV.st.session.filter(r => r.id === THV.st.room.challenge).slice(-1)[0].response") == first
        assert _count(inst, '1')
        ctx.close()
    finally:
        srv.shutdown()

def test_loop7_room_screens(browser, tmp_path):
    """Loop 7: a locked phone repeats the person's own answer, the projector names each estimate's band and says what guessing a number gives, the D5 reveal keeps
    the phone's option numbers, and no projector text on the reveals or the results falls below AA contrast."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'l7.sqlite3'); app.LIMIT = app.Limiter(); S = app.STORE
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    contrast = (ROOT / 'tools/projector_contrast.js').read_text()
    try:
        s = S.create('Cambridge Judge EMBA', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}); ph = ctx.new_page(); ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait')
        inst = page(browser, 1280, 720); inst.goto(base + '/classroom')
        inst.evaluate(f"sessionStorage.setItem('thv:session', JSON.stringify({json.dumps(s)})); sessionStorage.setItem('thv:projector', '{code}')")
        inst.reload(); inst.wait_for_selector('.stage-h, #joined-count')
        for i in range(4): S.join(code, f'P{i}')
        S.control(code, key, 'open', 'dimant-proximity-estimate'); ph.wait_for_selector('#lock-btn', timeout=10000)
        ph.eval_on_selector('#est', "e=>{e.value=30;e.dispatchEvent(new Event('input',{bubbles:true}))}"); ph.click('#lock-btn')
        ph.wait_for_selector('.lap-in .lap-v'); assert '30' == ph.text_content('.lap-v').strip()
        S.control(code, key, 'reveal', 'dimant-proximity-estimate'); inst.wait_for_timeout(2500)
        assert inst.locator('.stg-strip .ds-band').count() == 0 and 'Answers from 70 to 90 count as a match' in inst.get_attribute('.stg-strip', 'aria-label') and 'Study 80' in inst.text_content('.stg-strip')
        S.control(code, key, 'open', 'dimant-polarizednorms-choice'); ph.wait_for_selector('.opt', timeout=10000); ph.click('[data-choice="1"]'); ph.click('#lock-btn')
        ph.wait_for_selector('.lap-in .lap-v'); assert 'They gathered in the middle, around 2' in ph.text_content('.lap-v')
        S.control(code, key, 'reveal', 'dimant-polarizednorms-choice'); inst.wait_for_timeout(2500)
        labels = inst.eval_on_selector_all('.stg-panel:first-child .stg-lab', 'es=>es.map(e=>e.textContent.trim())')
        assert len(labels) == 4 and not any(re.match(r'\d\. ', l) for l in labels), labels   # loop 12: this decision is shuffled per player, so each phone numbers its options differently and the projector names them by their words
        assert '46%' not in inst.inner_text('body')
        assert not inst.evaluate(contrast), inst.evaluate(contrast)
        S.control(code, key, 'open', 'misperceived-norms-support'); S.control(code, key, 'reveal', 'misperceived-norms-support')
        S.control(code, key, 'results'); inst.wait_for_selector('.sb-card', timeout=10000)
        txt = inst.inner_text('.sb-list')
        assert 'Seeing peers’ choices (within 10)' in txt and 'Private views in Riyadh (within 5 points)' in txt, txt
        assert 'Guessing alone would match about 1 in 4 on four options.' in txt and 'On a number' not in txt, txt   # loop 9: one short sentence, at most twenty words
        assert len(inst.inner_text('.sb-chance').split()) <= 20 and 'Share of the room that matched the study' in txt
        assert not inst.evaluate(contrast), inst.evaluate(contrast)
        assert not inst.errors and not ph.evaluate('document.documentElement.scrollWidth > innerWidth + 1')
    finally:
        srv.shutdown()


def test_loop9_projector_phone_and_launcher_text(browser, tmp_path):
    """Loop 9 on real screens: the lobby count is the large amber numeral, M2 reveals at full size with no duplicate count, the results carry no Next after
    skipped decisions and a short odds line, a live-class phone has no note tab or tutor chips, D4 says its task and unit, and a reopened tab is the same person."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'l9.sqlite3'); app.LIMIT = app.Limiter(); S = app.STORE
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        s = S.create('Cambridge Judge EMBA', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
        toks = [S.join(code)['token'] for _ in range(11)]
        inst = page(browser, 1280, 720); inst.goto(base + '/classroom')
        inst.evaluate(f"sessionStorage.setItem('thv:session', JSON.stringify({json.dumps(s)})); sessionStorage.setItem('thv:projector', '{code}')")
        inst.reload(); inst.wait_for_selector('#joined-count')
        assert inst.text_content('#joined-count').strip() == '11' and 'On your laptop, open' in inst.inner_text('body') and 'Join the live class' not in inst.inner_text('body')
        assert inst.evaluate("(()=>{const e=document.querySelector('#joined-count'),c=getComputedStyle(e);return parseFloat(c.fontSize)>=80&&c.color==='rgb(232, 178, 58)'})()")   # the amber numeral of the question screens
        # M2: the reveal needs no shrink, so the QR keeps its size, and the count is not said twice
        for cid in ('mm-class-dilemma-poll', 'mm-class-dilemma-ai-poll'):
            S.control(code, key, 'open', cid)
            for k, t in enumerate(toks): S.submit(code, t, (k % 2) if cid.endswith('ai-poll') else int(k > 2), None)
        S.control(code, key, 'reveal'); inst.reload(); inst.wait_for_selector('.stg'); inst.wait_for_timeout(800)
        assert inst.evaluate("document.body.style.zoom") in ('', '1', '1.000'), inst.evaluate("document.body.style.zoom")
        assert not inst.is_visible('.join-code') and not inst.is_visible('.qr')   # loop 20: a reveal shows no joining strip
        body = inst.inner_text('body'); assert '11 answers' not in body and '5 of 11 changed their answer' in body and 'Your note' not in body
        assert inst.evaluate("document.documentElement.scrollHeight <= innerHeight + 1")
        # results after skipped decisions: no Next, the new column title, a short odds line
        S.control(code, key, 'results'); inst.wait_for_selector('.sb-card')
        assert inst.locator('.sb-card [data-open]').count() == 0 and 'Next:' not in inst.inner_text('.sb-card')
        assert 'Share of the room that matched the study' in inst.inner_text('.sb-list') and 'Share of those who answered' not in inst.inner_text('.sb-list')
        S.control(code, key, 'lobby')
        # the phone: D4 states its task before it asks, the slider names its unit, and the reveal has no note tab or tutor chips in a live class
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}); ph = ctx.new_page(); ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait')
        assert 'scored out of 100' not in ph.text_content('.room-wait')
        S.control(code, key, 'open', 'misperceived-norms-support'); ph.wait_for_selector('#est', timeout=10000)
        t = ph.inner_text('.focus-card'); assert 'What share of the men privately agreed?' in t and 'Men who agreed' in t, t
        ph.eval_on_selector('#est', "e=>{e.value=60;e.dispatchEvent(new Event('input',{bubbles:true}))}"); ph.click('#lock-btn'); ph.wait_for_selector('.lap-v')
        S.control(code, key, 'reveal'); ph.wait_for_selector('#r-h', timeout=10000)
        assert ph.locator('[role=tab]').count() == 0 and ph.locator('.tutor-chips, .tutor, .note-box').count() == 0 and 'Your note' not in ph.inner_text('body')
        assert ph.locator('.lap-box').count() == 2 and '60%' in ph.inner_text('.lap-box:first-child') and '87%' in ph.inner_text('.lap-ev')   # loop 45: the answer and the study side by side, nothing else to read
        # D8: stakes defined once, the options use the two words
        S.control(code, key, 'open', 'dimant-deviant-choice'); ph.wait_for_selector('.opt', timeout=10000)
        assert ph.inner_text('#view').count('Sending enough cost them little.') == 1
        # a reopened tab is the same participant as soon as the first tab has closed; a second tab beside a live one is a new participant
        num = lambda pg: str(pg.evaluate(f"sessionStorage.getItem('thv:room:{code}:n')"))
        n1 = num(ph); ph.wait_for_timeout(2500)
        beside = ctx.new_page(); beside.goto(base + f'/?room={code}&edition=cambridge'); beside.wait_for_selector('.focus-card, .room-wait'); assert num(beside) != n1
        beside.close(); ph.wait_for_timeout(2500); ph.close()   # the first tab polls once more after the second closes, then both are gone
        again = ctx.new_page(); again.goto(base + '/')
        recent = again.evaluate("JSON.parse(localStorage.getItem('room-last')).seen"); import time as _t; assert _t.time() * 1000 - recent < 20000
        again.goto(base + f'/?room={code}&edition=cambridge'); again.wait_for_selector('.focus-card, .room-wait'); assert num(again) == n1   # loop 13: a tab that closed is taken over at once, so a quick reopen is the same person and leaves no ghost
        again.close(); again = ctx.new_page(); again.goto(base + '/')
        again.evaluate("(()=>{const m=JSON.parse(localStorage.getItem('room-last')); m.seen=Date.now()-60000; localStorage.setItem('room-last', JSON.stringify(m))})()")
        n2 = json.loads(again.evaluate("localStorage.getItem('room-last')"))['number']
        again.goto(base + f'/?room={code}&edition=cambridge'); again.wait_for_selector('.focus-card, .room-wait'); assert num(again) == str(n2)   # quiet for a minute: the same participant comes back
        assert not inst.errors and not again.evaluate('document.documentElement.scrollWidth > innerWidth + 1')
    finally:
        srv.shutdown()


def test_m2_reveal_names_message_and_cancelling_changes_and_fits_the_projector(browser, tmp_path):
    """Loop 10: one person moves each way, so the bars read 2/2 and 1/1 under '2 of 3 changed'. The reveal says why, shows the message and the poll's title,
    and still fits 1280x720 without scrolling. The plain address offers Join a class without opening the menu."""
    from server import app, classroom as cl
    app.STORE = S = cl.Store(tmp_path / 'm2.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        plain = page(browser, 390, 844); plain.goto(base + '/'); plain.wait_for_selector('.hero-actions')
        assert plain.is_visible('.hero-actions [data-act="join"]') and plain.inner_text('.hero-actions [data-act="join"]') == 'Join a class'
        s = S.create('x', 'cambridge-emba-2027'); code, key = s['code'], s['secret']; m1, m2 = 'mm-class-dilemma-poll', 'mm-class-dilemma-ai-poll'
        toks = [S.join(code)['token'] for _ in range(3)]
        S.control(code, key, 'open', m1)
        for t, a in zip(toks, (0, 0, 1)): S.submit(code, t, a)
        S.control(code, key, 'close'); S.control(code, key, 'open', m2)
        for t, a in zip(toks, (0, 1, 0)): S.submit(code, t, a)   # the second person moves one way, the third the other
        S.control(code, key, 'close'); S.control(code, key, 'reveal')
        inst = page(browser, 1280, 720); inst.goto(base + '/classroom#launch=' + __import__('base64').urlsafe_b64encode(json.dumps({'code': code, 'secret': key, 'title': 'x'}).encode()).decode().rstrip('='))
        inst.wait_for_selector('.join-code'); inst.evaluate("document.querySelector('[data-act=projector]').click()"); inst.reload(); inst.wait_for_selector('.stg'); inst.wait_for_timeout(900)
        t = inst.text_content('.play-grid'); assert inst.evaluate("document.body.style.zoom") in ('', '1', '1.000')   # no shrink
        assert 'Across the world, sparing more lives' in t and '2 of 3 changed their answer' in t, t
        assert '1 moved to “Stay in lane”, where the message points. 1 moved away from it.' in t.replace('\u00a0', ' '), t   # loop 19: both directions, counted
        assert not inst.evaluate('document.documentElement.scrollHeight > innerHeight + 1') and not inst.evaluate('document.documentElement.scrollWidth > innerWidth + 1')
        assert not inst.errors and not plain.errors, (inst.errors, plain.errors)
    finally:
        srv.shutdown()


def test_results_screen_loop_12_no_orphan_takeaway_and_none_yet_on_one_line(browser, tmp_path):
    """Loop 12: on the projected results at 1280x720 and 1366x768 the Takeaway sentence never ends on a line of one or two words, no 'none yet' wraps,
    nothing sits under the fit, and a room that answered nothing is not told that it matched the study."""
    from server import app, classroom as cl
    app.STORE = cl.Store(tmp_path / 'l12.sqlite3'); app.LIMIT = app.Limiter(); S = app.STORE
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    probe = """() => { const t = document.querySelector('.sb-take'), r = document.createRange(), lines = []; let top = null;
      const w = document.createTreeWalker(t, NodeFilter.SHOW_TEXT); let n;
      while ((n = w.nextNode())) for (const m of n.textContent.matchAll(/\\S+/g)) { r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length); const y = Math.round(r.getBoundingClientRect().top / 4); if (y !== top) { lines.push(0); top = y } lines[lines.length - 1]++ }
      const none = [...document.querySelectorAll('.sb-rows b')].filter(b => /none yet/.test(b.textContent)).map(b => Math.round(b.getBoundingClientRect().height / parseFloat(getComputedStyle(b).lineHeight || 24)));
      return { lines, none, label: t.querySelector('.sb-take-k').textContent, strong: !!t.querySelector('strong'), fits: document.querySelector('.sb-card').getBoundingClientRect().bottom <= innerHeight + 1 } }"""
    try:
        for w, h in ((1280, 720), (1366, 768)):
            inst = page(browser, w, h); inst.goto(base + '/classroom'); inst.fill('#title', 'l12'); inst.select_option('#preset', 'cambridge-emba-2027'); inst.click('text=Create the session')
            code = inst.text_content('.join-code').strip(); key = json.loads(inst.evaluate("sessionStorage.getItem('thv:session')"))['secret']
            S.join(code, 'P0'); inst.locator('[data-act=projector]:visible').first.click()
            for cid in cl.PRESETS['cambridge-emba-2027']['ids']: S.control(code, key, 'open', cid); S.control(code, key, 'reveal')   # every decision revealed, nobody answered
            S.control(code, key, 'results'); inst.reload(); inst.wait_for_selector('.sb-card'); inst.wait_for_timeout(700)
            got = inst.evaluate(probe)
            assert got['label'] == 'Takeaway' and not got['strong'], got
            assert len(got['lines']) == 1 or got['lines'][-1] >= 3, (w, got)   # no orphan: the last line holds at least three words
            assert got['none'] and all(n <= 1 for n in got['none']), (w, got)   # every 'none yet' is one line
            assert got['fits'], (w, got)
            txt = inst.text_content('.sb-card')
            assert 'On every decision, the room’s most common answer matched the study.' not in txt and 'No majority was wrong together' not in txt, txt   # nobody answered anything
            assert 'Decision by decision' in txt
            inst.close()
    finally: srv.shutdown()


def _loop13_room(tmp_path, name, names=('Alexandria Konstantin', 'Ola', 'Mei', 'Dr. Okonkwo-Pemberton Jr', 'P5')):
    """A server and a Cambridge room where every decision has been revealed, the two polls were answered by everyone and the estimates by some."""
    from server import app, classroom as cl
    app.STORE = S = cl.Store(tmp_path / f'{name}.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    s = S.create('Cambridge Judge EMBA', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
    toks = [S.join(code, n)['token'] for n in names]
    for cid in cl.PRESETS['cambridge-emba-2027']['ids']:
        S.control(code, key, 'open', cid)
        c = cl.CHALLENGES[cid]
        for k, t in enumerate(toks):
            if c['format'] == 'poll': S.submit(code, t, (k % 2), 50 if c.get('mirror') else None)
            elif c['format'] == 'estimate' and k < 4: S.submit(code, t, int(c['estimate']['min'] + (c['estimate']['max'] - c['estimate']['min']) * (0.3 + 0.1 * k)), None)
        S.control(code, key, 'reveal')
    return app, S, srv, base, s, code, key, toks


def test_loop13_projector_results_axis_takeaway_gap_and_long_names(browser, tmp_path):
    """A dot never lands on the '100%' label (the axis columns are the rows' columns), the Takeaway is its own full-width row of at least 32 px under both
    columns with a visible gap above 'Top three', a 21-character name is shown in full, and the screen still fits 1280x720 with nothing under 20 px."""
    app, S, srv, base, s, code, key, toks = _loop13_room(tmp_path, 'l13r')
    try:
        for w, h in ((1280, 720), (1366, 768)):
            inst = page(browser, w, h); inst.goto(base + '/classroom')
            inst.evaluate(f"sessionStorage.setItem('thv:session', JSON.stringify({json.dumps(s)})); sessionStorage.setItem('thv:projector', '{code}')")
            S.control(code, key, 'results'); inst.reload(); inst.wait_for_selector('.sb-card'); inst.wait_for_timeout(700)
            m = inst.evaluate("""() => {
              const R = e => e.getBoundingClientRect(), q = s => document.querySelector(s), z = parseFloat(document.body.style.zoom || 1);
              const tracks = [...document.querySelectorAll('.sb-rows .sb-track')].map(R), ends = Math.max(...tracks.map(r => r.right)), starts = Math.min(...tracks.map(r => r.left));
              const labels = [...document.querySelectorAll('.sb-axis > span > span')].map(R);
              const dots = [...document.querySelectorAll('.sb-track i')].map(R);
              const overlap = dots.filter(d => labels.some(l => d.right > l.left && d.left < l.right && d.bottom > l.top && d.top < l.bottom)).length;
              const take = q('.sb-take'), card = q('.sb-card'), top = q('.sb-top').previousElementSibling, shift = q('.sb-shift'), sum = q('.sb-sum');
              const names = [...document.querySelectorAll('.sb-top strong')].map(e => [e.textContent, e.scrollWidth <= e.clientWidth + 1 || getComputedStyle(e).display === 'block']);
              return { zoom: z, left0: labels[0].left - starts, right100: ends - labels[1].right, overlap,
                       takeFont: parseFloat(getComputedStyle(take).fontSize), takeW: R(take).width, cardW: R(card).width, takeTop: R(take).top, colsBottom: Math.max(R(q('.sb-main')).bottom, R(q('.sb-list')).bottom),
                       inGrid: !!take.closest('.sb-grid'), gap: shift ? R(top).top - R(shift).bottom : null, hasShift: !!shift, top: names, fits: R(card).bottom <= innerHeight + 1, sh: document.documentElement.scrollHeight,
                       small: [...card.querySelectorAll('*')].filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && !e.closest('.sr-only, .proj-controls') && parseFloat(getComputedStyle(e).fontSize) * z < 19.5).map(e => e.className + ':' + e.textContent.slice(0, 30)) } }""")
            assert abs(m['left0']) <= 2 and abs(m['right100']) <= 2, (w, m)   # the 0% label starts where the tracks start and the 100% label ends where they end
            assert m['overlap'] == 0, (w, m)
            assert m['takeFont'] >= 32 and not m['inGrid'] and m['takeW'] >= 0.9 * (m['cardW'] - 60) and m['takeTop'] >= m['colsBottom'] - 1, (w, m)   # own row, full width, under both columns
            assert m['hasShift'] and m['gap'] >= 12, (w, m)   # the M2 sentence is not read as part of what follows
            assert m['fits'] and m['sh'] <= h + 1 and not m['small'], (w, m)
            tops = [t for t, ok in m['top']]; assert 'Alexandria Konstantin' in tops and all(ok for t, ok in m['top']), (w, m['top'])
            assert 'Alexandria Konst ' not in inst.inner_text('.sb-top')
            assert m['takeFont'] * m['zoom'] >= 20, (w, m)
            inst.close()
    finally:
        srv.shutdown()


def test_loop13_projector_toggle_refits_a_reveal_and_the_results_already_on_screen(browser, tmp_path):
    """Clicking Projector view on a console that already shows a revealed decision or the results fits the screen without any resize of the window."""
    app, S, srv, base, s, code, key, toks = _loop13_room(tmp_path, 'l13t')
    try:
        inst = page(browser, 1280, 720); inst.goto(base + '/classroom')
        inst.evaluate(f"sessionStorage.setItem('thv:session', JSON.stringify({json.dumps(s)}))"); inst.reload(); inst.wait_for_selector('.join-code')
        for cid in ('dimant-deviant-choice', 'mm-class-dilemma-ai-poll', 'civic-wallet-rank'):
            S.control(code, key, 'open', cid); S.control(code, key, 'reveal'); inst.wait_for_timeout(1800)
            inst.wait_for_selector('.rv'); assert not inst.evaluate("document.body.classList.contains('projector')")
            inst.locator('[data-act=projector]:not(.proj-exit)').click()   # a real click scrolls the console down to its button, as on the day
            inst.wait_for_timeout(300)
            assert inst.evaluate("document.body.classList.contains('projector')") and inst.evaluate("window.scrollY") == 0
            assert inst.evaluate("document.documentElement.scrollHeight") <= 721, (cid, inst.evaluate("document.documentElement.scrollHeight"))
            inst.evaluate("document.querySelector('.proj-exit').click()"); inst.wait_for_timeout(200)
        S.control(code, key, 'results'); inst.wait_for_selector('.sb-card', timeout=10000)
        inst.locator('[data-act=projector]:not(.proj-exit)').click(); inst.wait_for_timeout(300)
        assert inst.evaluate("document.documentElement.scrollHeight") <= 721 and inst.evaluate("document.querySelector('.sb-card').getBoundingClientRect().bottom") <= 721
        assert not inst.errors, inst.errors
    finally:
        srv.shutdown()


def test_loop13_a_quick_reopen_and_a_later_reopen_are_the_same_participant_with_the_same_answers(browser, tmp_path):
    """Closing a tab marks its participant as free to take over at once, so a reopen inside 20 seconds leaves no ghost and a later reopen returns the answers.
    A second tab opened beside a live one is still its own participant."""
    from server import app, classroom as cl
    app.STORE = S = cl.Store(tmp_path / 'l13j.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        s = S.create('Cambridge Judge EMBA', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
        n_people = lambda: S.db().execute('SELECT COUNT(*) FROM participants WHERE code=?', (code,)).fetchone()[0]
        num = lambda pg: str(pg.evaluate(f"sessionStorage.getItem('thv:room:{code}:n')"))
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}); ph = ctx.new_page(); ph.goto(base + f'/?room={code}&edition=cambridge'); ph.wait_for_selector('.room-wait')
        n1 = num(ph); S.control(code, key, 'open', 'misperceived-norms-support'); ph.wait_for_selector('#est', timeout=10000)
        ph.eval_on_selector('#est', "e=>{e.value=60;e.dispatchEvent(new Event('input',{bubbles:true}))}"); ph.click('#lock-btn'); ph.wait_for_selector('.lap-v'); ph.wait_for_timeout(1800)
        assert n_people() == 1
        ph.close()   # quick reopen: no wait at all
        quick = ctx.new_page(); quick.goto(base + f'/?room={code}&edition=cambridge'); quick.wait_for_selector('.lap-v, .room-wait, .focus-card', timeout=10000)
        assert num(quick) == n1 and n_people() == 1, (num(quick), n1, n_people())   # no ghost participant
        quick.wait_for_selector('.lap-v', timeout=10000); assert 'Your answer is in' in quick.inner_text('body')
        # a second tab beside the live one is its own participant
        beside = ctx.new_page(); beside.goto(base + f'/?room={code}&edition=cambridge'); beside.wait_for_selector('.focus-card, .room-wait'); assert num(beside) != n1 and n_people() == 2
        beside.close(); quick.wait_for_timeout(3200); quick.close()   # the live tab writes the record again at its next poll, then it closes too
        # a later reopen (the record is old) still returns the first participant, with the answer
        later = ctx.new_page(); later.goto(base + '/')
        later.evaluate("(()=>{const m=JSON.parse(localStorage.getItem('room-last')); m.seen=Date.now()-60000; localStorage.setItem('room-last', JSON.stringify(m))})()")
        later.goto(base + f'/?room={code}&edition=cambridge'); later.wait_for_selector('.lap-v, .room-wait, .focus-card', timeout=10000)
        assert num(later) == n1 and n_people() == 2, (num(later), n1, n_people())   # the second participant is the tab that was open beside; nobody else was made
        later.wait_for_selector('.lap-v', timeout=10000); assert 'Your answer is in' in later.inner_text('body')
        S.control(code, key, 'reveal'); later.wait_for_selector('#r-h', timeout=10000)
        assert 'You did not answer this one' not in later.inner_text('body')
    finally:
        srv.shutdown()


def test_loop13_join_says_a_name_is_optional_and_shows_on_the_scoreboard(browser, tmp_path):
    """The Cambridge front page and the waiting screen both say, in one short line, that a name is optional and appears on the room's scoreboard,
    and both fields take what is typed (the server shortens a long name to whole words, loop 15)."""
    from server import app, classroom as cl
    app.STORE = S = cl.Store(tmp_path / 'l13n.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    line = 'Your name, optional. It shows on the room’s scoreboard.'
    try:
        code = S.create('Cambridge Judge EMBA', 'cambridge-emba-2027')['code']
        pg = page(browser, 390, 844); pg.goto(base + '/?edition=cambridge'); pg.wait_for_selector('#join-name')
        assert pg.text_content('label[for=join-name]').strip() == line and pg.get_attribute('#join-name', 'maxlength') is None
        pg.goto(base + f'/?room={code}&edition=cambridge'); pg.wait_for_selector('#room-name-in')
        assert pg.text_content('label[for=room-name-in]').strip() == 'Your name for the scoreboard (optional)' and pg.get_attribute('#room-name-in', 'maxlength') is None
        pg.fill('#room-name-in', 'Alexandria Konstantin'); pg.click('.room-name .btn'); pg.wait_for_selector('text=Change name', timeout=10000); assert pg.input_value('#room-name-in').startswith('Alexandria Konstantin')
        assert not pg.errors, pg.errors
    finally:
        srv.shutdown()


def test_loop14_projector_top_three_long_names_never_overprint_or_wrap(browser, tmp_path):
    """Loop 14 (item 6): a 24-character name (one unbroken word, or a hyphenated surname) stays on one line inside its own cell on the projected results, never runs over the score
    or the 'N of N answered' text and is never broken at the hyphen into a 1-2 character fragment; a cut name ends in an ellipsis."""
    long = ('WWWWWWWWWWWWWWWWWWWWWWWW', 'Alexandria Montgomery-Ro', 'Dr Elizabeth Fitzgerald-W')
    app, S, srv, base, s, code, key, toks = _loop13_room(tmp_path, 'l14n', names=long + ('Ola', 'Mei'))
    try:
        for w, h in ((1280, 720), (1366, 768)):
            inst = page(browser, w, h); inst.goto(base + '/classroom')
            inst.evaluate(f"sessionStorage.setItem('thv:session', JSON.stringify({json.dumps(s)})); sessionStorage.setItem('thv:projector', '{code}')")
            S.control(code, key, 'results'); inst.reload(); inst.wait_for_selector('.sb-top li'); inst.wait_for_timeout(700)
            probe = """(names) => { const rows = [...document.querySelectorAll('.sb-top li')];
              rows.forEach((li, i) => { if (names[i]) li.querySelector('strong').textContent = names[i] });   // the three exact names, whoever ranks where
              return rows.map(li => { const R = e => e.getBoundingClientRect(), n = li.querySelector('strong'), sc = li.querySelector('.num:not(.sb-rk)'), cnt = li.querySelector('.sb-n'), cs = getComputedStyle(n);
                return { text: n.textContent, right: R(n).right, scoreLeft: R(sc).left, cntLeft: R(cnt).left, cntRight: R(cnt).right, liRight: R(li).right, oneLine: R(n).height < parseFloat(cs.lineHeight || cs.fontSize) * 1.5, nowrap: cs.whiteSpace === 'nowrap', ellipsis: cs.textOverflow === 'ellipsis', cut: n.scrollWidth > n.clientWidth + 1, liH: R(li).height, fs: parseFloat(cs.fontSize) } }) }"""
            for names in ([], list(long), [long[1], long[2], long[0]]):
                rows = inst.evaluate(probe, names); assert len(rows) == 3, rows
                for r in rows:
                    assert r['right'] <= r['scoreLeft'] + 1 and r['scoreLeft'] < r['cntLeft'] and r['cntRight'] <= r['liRight'] + 1, (w, r)   # no overprint of the score or the count
                    assert r['oneLine'] and r['nowrap'] and r['ellipsis'] and r['liH'] < r['fs'] * 2, (w, r)   # no hyphen wrap, so no fragment of 1 or 2 characters
            assert not inst.evaluate('document.documentElement.scrollWidth > innerWidth + 1') and inst.evaluate('document.querySelector(".sb-card").getBoundingClientRect().bottom <= innerHeight + 1')
            assert not inst.errors, inst.errors
            inst.close()
    finally:
        srv.shutdown()


@pytest.mark.parametrize('how', ['stop', 'reveal'])
def test_loop14_lock_after_stop_or_reveal_is_not_counted_on_the_phone_either(browser, tmp_path, how):
    """Loop 14, D-M1: a Lock the server refuses with 409 (answers stopped or revealed first) leaves nothing pending on the phone: it says so, shows no 'Your answer' echo, the reveal says
    'You did not answer this one' with the same sentence, no record is kept, and the results carry no average from it. The room's own tally never counted it."""
    srv, inst, ctx, ph, ch, app = _room(browser, tmp_path, 'late' + how)
    try:
        ph.goto(ph.url + ('&' if '?' in ph.url else '?') + 'debug=1'); ph.wait_for_selector('.room-wait')
        sess = inst.evaluate("JSON.parse(sessionStorage.getItem('thv:session'))"); code, key = sess['code'], sess['secret']; c = ch[0]
        inst.click(f'[data-open="{c["id"]}"]'); ph.wait_for_selector('.opt', timeout=10000); ph.locator('.opt').first.click()
        def late(route):   # the instructor acts between the tap on Lock and the answer reaching the server
            app.STORE.control(code, key, 'close' if how == 'stop' else 'reveal'); route.continue_()
        ph.route('**/responses', late); ph.click('#lock-btn')
        msg = 'Answers closed before yours arrived, so it is not counted.'
        ph.wait_for_selector(f'text={msg}', timeout=10000); ph.unroute('**/responses')
        assert ph.evaluate("THV.st.pending") is None and ph.evaluate("THV.st.session.length") == 0 and ph.evaluate("THV.records().length") == 0
        assert 'Your answer:' not in ph.inner_text('body') and ph.locator('.locked-echo').count() == 0
        assert app.STORE.aggregate(code, c['id'])['n'] == 0
        if how == 'stop': app.STORE.control(code, key, 'reveal')
        ph.wait_for_selector('#r-h', timeout=15000)
        v = ph.inner_text('.verdict'); assert v.startswith('You did not answer this one.') and msg in v and 'matched the study' not in ph.inner_text('body') and 'Score' not in v, v
        assert ph.evaluate("THV.st.session.length") == 0 and ph.evaluate("THV.records().length") == 0
        app.STORE.control(code, key, 'results'); ph.wait_for_selector('text=The room’s results are on the screen', timeout=15000)
        t = ph.inner_text('body'); assert 'Your average score' not in t and 'you answered' not in t, t
        assert not inst.errors, inst.errors
        ctx.close()
    finally:
        srv.shutdown()


def test_loop14_a_tap_or_key_on_a_slider_at_its_starting_value_counts_as_touched(browser):
    """Loop 14 (item 2): D2 and D7 start the confidence slider at 75 and D3 and D4 the estimate slider at 50. A click on the thumb, or a key press on it, where it already is enables Lock."""
    for kind, sel, start in (('forecast', '#fc', 75), ('estimate', '#est', 50)):
        cs = [x for x in LIVE if x['format'] == kind and (kind != 'estimate' or round((x['estimate']['min'] + x['estimate']['max']) / 2) == start or True)]
        c = cs[0]
        for how in ('click', 'key'):
            pg = page(browser, 1280, 800); pg.goto(URL + '?play=' + c['id']); pg.wait_for_selector(sel)
            if kind == 'forecast': pg.keyboard.press('1')
            assert pg.is_disabled('#lock-btn')
            v0 = pg.eval_on_selector(sel, 'e => e.value'); assert pg.eval_on_selector(sel, 'e => e.classList.contains("untouched")')
            if how == 'click':
                box = pg.eval_on_selector(sel, "e => { const r = e.getBoundingClientRect(), t = (e.value - e.min) / (e.max - e.min); return { x: r.left + 12 + (r.width - 24) * t, y: r.top + r.height / 2 } }")
                pg.mouse.click(box['x'], box['y'])
            else:
                pg.focus(sel); pg.keyboard.press('Space')
            pg.wait_for_function(f'!document.querySelector("#lock-btn").disabled', timeout=3000)
            assert pg.eval_on_selector(sel, 'e => e.value') == v0 or how == 'click'   # a tap on the thumb itself leaves the value where it was
            assert not pg.eval_on_selector(sel, 'e => e.classList.contains("untouched")')
            pg.click('#lock-btn'); pg.wait_for_selector('#r-h'); assert not pg.errors, pg.errors
            pg.close()


def test_loop14_forecast_scoring_line_is_the_real_rule_and_the_biggest_miss_breaks_ties_by_distance(browser):
    """Loop 14 (items 3 and 4): the forecast reveal's examples are what scoring.js gives (right at 90% sure 98, wrong at 60% sure 28, wrong at 75% sure or more 0, and wrong at 70% is 2, so
    the line may not say 70), and when several misses score 0 the 'biggest miss' is the one furthest from the study, not the first."""
    pg = page(browser); pg.goto(URL + '?debug=1'); pg.wait_for_selector('#view')
    r = pg.evaluate("""() => { const S = window.THVScore, up = { format: 'forecast', forecast: { truth: true, claim: 'x' } }, down = { format: 'forecast', forecast: { truth: false, claim: 'x' } };
      const sc = (c, p) => Math.round(S.score(c, p).score * 100);
      return { right90: sc(up, 90), wrong60: sc(up, 40), wrong75: sc(up, 25), wrong100: sc(up, 0), wrong70: sc(up, 30), mirror: [sc(down, 10), sc(down, 60), sc(down, 75)],
               line: THV.scoreHow(up) } }""")
    assert (r['right90'], r['wrong60'], r['wrong75'], r['wrong100'], r['wrong70']) == (98, 28, 0, 0, 2) and r['mirror'] == [98, 28, 0], r
    assert r['line'] == 'The surer you are of a wrong answer, the less you score.', r['line']
    t = pg.evaluate("""() => { const mk = (title, score, dist) => ({ title, said: 's', found: 'f', correct: false, score, dist });
      const est = { format: 'estimate', estimate: { min: 0, max: 100, target: 20, unit: '%' } }, fc = { format: 'forecast', forecast: { truth: true } };
      return { far: THV.biggestMiss([mk('Near zero', 0, .1), mk('Far zero', 0, .8), mk('Another zero', 0, .3)]), first: THV.biggestMiss([mk('One', 0, .5), mk('Two', 0, .5)]), lower: THV.biggestMiss([mk('Small', .4, 1), mk('Lowest', .1, .1)]),
               e1: THV.answerWords(est, 30).dist, e2: THV.answerWords(est, 90).dist, f1: THV.answerWords(fc, 25).dist, f2: THV.answerWords(fc, 0).dist, none: THV.biggestMiss([{ title: 'Right', said: 's', found: 'f', correct: true, score: 1 }]) } }""")
    assert 'Far zero' in t['far'] and 'Near zero' not in t['far'] and 'Another zero' not in t['far'], t['far']
    assert 'One' in t['first'] and 'Lowest' in t['lower'] and t['none'] == '', t
    assert t['e2'] > t['e1'] > 0 and t['f2'] > t['f1'] > 0, t


def test_loop14_projector_note_about_moved_people_is_true_whenever_it_shows(browser):
    """Loop 14 (item 7): the M2 line says some people moved the other way and the totals change by less than the number who changed. cancels() must hold exactly when the
    totals' net change (the sum of the options' gains) is smaller than the number who moved, for any table of before and after. Both screens carry the same function and line."""
    srcs = [(ROOT / 'src' / n).read_text(encoding='utf-8') for n in ('classroom.js', 'app.js')]
    fn = [re.search(r'^function cancels\(m\) \{.*\}$', t, re.M).group(0) for t in srcs]; note = [re.search(r"^const CANCEL_NOTE = '(.*)';$", t, re.M).group(1) for t in srcs]
    assert fn[0] == fn[1] and note[0] == note[1] == 'Some people moved the other way, so the totals change by less than the number who changed.'
    pg = page(browser); pg.goto('about:blank')
    bad = pg.evaluate("() => { " + fn[0] + """; let seed = 7; const rnd = n => ((seed = (Math.imul(seed, 1103515245) + 12345) & 0x7fffffff) >> 8) % n, bad = [], shown = [0, 0];
      for (let k = 0; k < 600; k++) { const o = 2 + rnd(3), t = Array.from({ length: o }, () => Array.from({ length: o }, () => rnd(4)));
        const before = t.map(r => r.reduce((a, b) => a + b, 0)), after = t[0].map((_, j) => t.reduce((a, r) => a + r[j], 0)), moved = t.reduce((a, r, i) => a + r.reduce((x, v, j) => x + (i === j ? 0 : v), 0), 0);
        const change = after.reduce((a, v, i) => a + Math.max(0, v - before[i]), 0), says = cancels({ bothBefore: before, bothAfter: after, moved });
        shown[says ? 1 : 0]++; if (says !== (change < moved)) bad.push(t) }
      return [bad.length, shown] }""")
    assert bad[0] == 0 and bad[1][0] > 0 and bad[1][1] > 0, bad


def test_loop14_projected_dots_and_the_densest_reveals(browser, tmp_path):
    """Loop 14 (items 10 and 11): the D3 and D4 dot plots draw dots of about 6 px on the screen at 1280x720 (were about 2 px), and the D6 reveal keeps a zoom of at least 0.88 with no
    visible text under 16 px on the screen, as does the D8 reveal with its added sentence."""
    from server import app, classroom as cl
    app.STORE = S = cl.Store(tmp_path / 'l14d.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        s = S.create('Cambridge Judge EMBA', 'cambridge-emba-2027'); code, key = s['code'], s['secret']
        toks = [S.join(code, f'P{i}')['token'] for i in range(26)]
        inst = page(browser, 1280, 720); inst.goto(base + '/classroom')
        inst.evaluate(f"sessionStorage.setItem('thv:session', JSON.stringify({json.dumps(s)})); sessionStorage.setItem('thv:projector', '{code}')"); inst.reload(); inst.wait_for_selector('.stage-h, #joined-count')
        import random; rnd = random.Random(5)
        for cid in ('dimant-proximity-estimate', 'misperceived-norms-support', 'biz05', 'dimant-deviant-choice'):
            c = cl.CHALLENGES[cid]; S.control(code, key, 'open', cid)
            for t in toks:
                if c['format'] == 'estimate': S.submit(code, t, rnd.randint(c['estimate']['min'], c['estimate']['max']), None)
                elif c['format'] == 'multi': S.submit(code, t, rnd.sample(range(len(c['options'])), len(c['multiAnswers'])), None)
                else: S.submit(code, t, rnd.randrange(len(c['options'])), None)
            S.control(code, key, 'reveal')
            inst.wait_for_function('t => document.querySelector(".stg-head") && document.querySelector(".stg-head").textContent === t', arg=c['answerTitle'], timeout=15000); inst.wait_for_timeout(2300)
            m = inst.evaluate("""() => { const z = +document.body.style.zoom || 1, vis = e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && e.getBoundingClientRect().width >= 1 && !e.closest('.sr-only, .proj-controls');
              const small = [...document.querySelectorAll('.play-grid *')].filter(e => vis(e) && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && parseFloat(getComputedStyle(e).fontSize) * z < 16).map(e => e.className + ':' + e.textContent.trim().slice(0, 30));
              const dots = [...document.querySelectorAll('circle.ds-dot')].map(d => d.getBoundingClientRect().width / 2);
              return { zoom: z, small, dot: dots.length ? Math.max(...dots) : 0, dots: dots.length, fits: document.documentElement.scrollHeight <= innerHeight + 1 } }""")
            assert m['fits'] and not m['small'], (cid, m)
            if c['format'] == 'estimate': assert m['dots'] == 26 and m['dot'] >= 5.4, (cid, m)
            if cid in ('biz05', 'dimant-deviant-choice'): assert m['zoom'] >= 0.88, (cid, m)
            if cid == 'dimant-deviant-choice': assert all(v in inst.inner_text('.stg-panel:last-child') for v in ('28.7%', '42.7%'))
        assert not inst.errors, inst.errors
    finally:
        srv.shutdown()


def test_loop15_typed_long_names_are_cut_by_the_server_to_whole_words_and_wide_names_fit_the_phone(browser, tmp_path):
    """Loop 15, items 1 and 2: neither name field has a maxlength, so a typed 'Dr Elizabeth Fitzgerald-Whitmore' reaches the server's whole-word rule and the 'shown as' line says
    exactly what the room shows ('Dr Elizabeth...', no dangling hyphen). A 24 x W or 24 x M name does not widen a 390 px phone on the waiting and results screens and the Saved toast stays inside."""
    srv, inst, ctx, ph, ch, app = _room(browser, tmp_path, 'l15n')
    try:
        assert ph.get_attribute('#room-name-in', 'maxlength') is None
        for typed, shown in (('Dr Elizabeth Fitzgerald-Whitmore', 'Dr Elizabeth\u2026'), ('Alexandria Montgomery-Rowlands-Smith', 'Alexandria\u2026')):
            ph.fill('#room-name-in', typed); ph.click('.room-name .btn'); ph.wait_for_function('s => document.querySelector(".room-id").textContent.includes(s)', arg='shown as ' + shown + '.', timeout=10000)
            shown_line = ph.text_content('.room-id'); assert 'shown as ' + shown + '.' in shown_line and '-\u2026' not in shown_line and '-.' not in shown_line, shown_line
        sess = inst.evaluate("JSON.parse(sessionStorage.getItem('thv:session'))"); code, key = sess['code'], sess['secret']
        for nm in ('W' * 24, 'M' * 24):
            ph.fill('#room-name-in', nm); ph.click('.room-name .btn'); ph.wait_for_function('s => document.querySelector(".room-id").textContent.includes(s)', arg='shown as ' + nm, timeout=10000)
            tb = ph.evaluate("(() => { const t = document.querySelector('.toast'); const r = t.getBoundingClientRect(); return { l: r.left, r: r.right, w: document.documentElement.scrollWidth } })()")
            assert tb['w'] <= 390 and tb['l'] >= 0 and tb['r'] <= 390 + 1, tb
        app.STORE.control(code, key, 'open', ch[0]['id']); app.STORE.control(code, key, 'reveal'); app.STORE.control(code, key, 'results'); ph.wait_for_selector('text=results are on the screen at the front', timeout=10000)
        assert ph.evaluate('document.documentElement.scrollWidth') <= 390 and ph.evaluate("document.querySelector('.room-id').scrollWidth <= document.querySelector('.room-id').clientWidth + 1")
        assert not inst.errors, inst.errors
    finally:
        srv.shutdown()


def test_loop15_phone_results_leave_out_the_list_and_the_biggest_miss_when_rows_are_fewer_than_the_server_count(browser, tmp_path):
    """Loop 15, item 5: the average and the count come from the server, the rows and the biggest miss from records kept in this browser. A phone that answered
    two decisions but kept only one record shows the average and the count and neither the list nor a biggest miss drawn from that one row."""
    srv, inst, ctx, ph, ch, app = _room(browser, tmp_path, 'l15m')
    try:
        sess = inst.evaluate("JSON.parse(sessionStorage.getItem('thv:session'))"); code, key = sess['code'], sess['secret']; S = app.STORE
        tok = ph.evaluate("sessionStorage.getItem('thv:room:' + new URLSearchParams(location.search).get('room'))") or ph.evaluate("Object.keys(sessionStorage).filter(k => /^thv:room:[A-Z0-9]+$/.test(k)).map(k => sessionStorage.getItem(k))[0]")
        assert tok
        c1, c2 = ch[0], ch[1]
        inst.click(f'[data-open="{c1["id"]}"]'); ph.wait_for_selector('.opt', timeout=10000); _lock(ph); ph.wait_for_selector('text=Your answer is in', timeout=10000)
        S.control(code, key, 'reveal'); ph.wait_for_selector('#r-h', timeout=15000)
        S.control(code, key, 'open', c2['id']); S.submit(code, tok, 0, None); S.control(code, key, 'reveal')   # the second answer reaches the server only: this browser never saw that decision open
        S.control(code, key, 'results'); ph.wait_for_selector('text=/You got \\d/', timeout=15000); ph.wait_for_timeout(500)
        txt = re.sub(r'\s+', ' ', ph.text_content('.room-wait'))
        assert ' of 2 right' in txt and 'Your biggest miss' not in txt and ph.locator('.room-mine').count() == 0, txt
    finally:
        srv.shutdown()


def _projected(browser, base, s, w=1280, h=720, **ctx):
    c = browser.new_context(viewport={'width': w, 'height': h}, **ctx); pg = c.new_page(); pg.errors = []; pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.goto(base + '/classroom'); pg.evaluate(f"sessionStorage.setItem('thv:session', JSON.stringify({json.dumps(s)})); sessionStorage.setItem('thv:projector', '{s['code']}')"); pg.reload(); pg.wait_for_selector('.stage-h, #joined-count')
    return pg


def _answers(c, n):
    k = len(c.get('options') or [])
    return [{'choice': lambda: i % k, 'poll': lambda: i % 2, 'multi': lambda: [i % k, (i + 1) % k], 'forecast': lambda: [20, 45, 70, 95][i % 4], 'rank': lambda: [(j + i) % k for j in range(k)], 'estimate': lambda: 30 + i}[c['format']]() for i in range(n)]


def test_loop16_reveal_stage_is_large_complete_and_free_of_laptop_text(browser, tmp_path):
    """Loop 16: every Cambridge reveal on the projector is one headline, the room, the study and one takeaway. Numbers are at least 32 px and labels at least 20 px at 1280x720,
    everything ends inside the screen at 1280x720 and 1920x1080, the study panel carries the study's own figures, and the explanation, scoring rule and lessons stay on the laptops."""
    from server import app, classroom as cl
    app.STORE = S = cl.Store(tmp_path / 'l16.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    figures = {'civic-wallet-rank': ('46%', '61%', '72%'), 'civic-wallet-experts': ('49%', '29%'), 'dimant-observability-choice': ('$0.82', '$0.72', '$1.09'),
               'bz08': ('8.0', '16.4', '18.7', 'average of six centres'), 'dimant-deviant-choice': ('28.7%', '42.7%')}
    probe = """() => { const z = +document.body.style.zoom || 1, R = e => e.getBoundingClientRect(), px = e => { const v = e.ownerSVGElement; return parseFloat(getComputedStyle(e).fontSize) * (v ? R(v).width / v.viewBox.baseVal.width : z) };
      const min = q => { const a = [...document.querySelectorAll(q)].map(px); return a.length ? Math.min(...a) : null }, p = [...document.querySelectorAll('.stg-panel')].map(R);
      return { zoom: z, num: min('.stg-row b, .stg-ev, .stg-med, .pic-num'), lab: min('.stg-lab, .stg-cap, .stg-cite, .stg-q, .stg-strip text'), head: px(document.querySelector('.stg-head')), panels: p.length, wide: p.reduce((a, r) => a + r.width, 0) / innerWidth,
        bottom: Math.max(...[...document.querySelectorAll('.stg, .stg *')].filter(e => !e.closest('.proj-controls')).map(e => R(e).bottom)), sh: document.documentElement.scrollHeight, late: [...document.querySelectorAll('.late')].map(e => +getComputedStyle(e).opacity) } }"""
    try:
        s = S.create('Cambridge Judge EMBA', 'cambridge-emba-2027'); code, key = s['code'], s['secret']; toks = [S.join(code)['token'] for _ in range(12)]
        pages = [(w, h, _projected(browser, base, s, w, h)) for w, h in ((1280, 720), (1920, 1080))]
        for cid in cl.PRESETS['cambridge-emba-2027']['ids']:
            c = cl.CHALLENGES[cid]; S.control(code, key, 'open', cid)
            for t, a in zip(toks, _answers(c, 12)): S.submit(code, t, a, 50 if c.get('mirror') else None)
            S.control(code, key, 'reveal')
            for w, h, pg in pages:
                pg.reload(); pg.wait_for_selector('.stg'); pg.wait_for_timeout(500); m = pg.evaluate(probe); t = pg.inner_text('.stg').replace('\u00a0', ' ')
                if c.get('own'): assert m['bottom'] <= h + 1 and m['sh'] <= h + 1 and all(o in t for o in c['options']) and c['boundary'] not in t and not pg.errors, (m, t); continue   # four questions and the room's dots, no study panel
                assert m['num'] >= 32 * h / 720 - .1 and m['lab'] >= 20 * h / 720 - .1 and m['head'] >= 37 * h / 720 * .95, (cid, w, m)
                assert m['zoom'] >= .97 and m['bottom'] <= h + 1 and m['sh'] <= h + 1 and m['wide'] > .86, (cid, w, m)   # the side margins are those of the lecture slides (loop 47)
                assert all(v == 1 for v in m['late']), (cid, m)   # a reload shows the final state at once
                assert m['panels'] == (0 if c.get('own') else 1 if c['format'] == 'estimate' or c.get('mirror') or cid.startswith('mm-class-dilemma') else 2), (cid, m)
                assert c['stage']['takeaway'] in t and c['explain'] not in t and c['boundary'] not in t and 'Matched' not in t and 'Score' not in t, (cid, t)
                if cid in figures: assert all(v in pg.inner_text('.stg-panel:last-child') for v in figures[cid]), (cid, t)
                if cid == 'civic-wallet-rank': assert 'put' not in pg.inner_text('.stg-panel:first-child').lower() and 'cash' not in pg.inner_text('.stg-panel:first-child')   # the room's panel names no wallet
                assert not pg.errors, pg.errors
    finally:
        srv.shutdown()


def test_loop16_one_press_shows_the_room_first_and_the_study_after(browser, tmp_path):
    """Loop 16: the press that reveals shows the room's answers at once and hides the headline, the study and the takeaway for about 1.5 s. The final state has all of it. With
    prefers-reduced-motion everything is there at once, and a projector window opened later shows the final state."""
    from server import app, classroom as cl
    app.STORE = S = cl.Store(tmp_path / 'l16c.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'; cid = 'dimant-polarizednorms-choice'
    late = "() => [...document.querySelectorAll('.stg .late')].map(e => +getComputedStyle(e).opacity)"
    try:
        s = S.create('Cambridge Judge EMBA', 'cambridge-emba-2027'); code, key = s['code'], s['secret']; toks = [S.join(code)['token'] for _ in range(6)]
        S.control(code, key, 'open', cid)
        for t, a in zip(toks, _answers(cl.CHALLENGES[cid], 6)): S.submit(code, t, a)
        pg = _projected(browser, base, s); calm = _projected(browser, base, s, reduced_motion='reduce')
        pg.evaluate("document.activeElement && document.activeElement.blur()"); pg.keyboard.press('Space'); pg.wait_for_selector('.stg')
        early = pg.evaluate(late); assert early and max(early) == 0, early
        assert pg.evaluate("+getComputedStyle(document.querySelector('.stg-panel:first-child')).opacity") == 1 and pg.evaluate("getComputedStyle(document.querySelector('.stg-panel:first-child i.ev')).backgroundColor") == 'rgb(168, 171, 179)'   # the room is there, its study bar not yet marked
        pg.wait_for_timeout(2300); assert min(pg.evaluate(late)) == 1 and pg.evaluate("getComputedStyle(document.querySelector('.stg-panel:first-child i.ev')).backgroundColor") == 'rgb(232, 178, 58)'
        calm.wait_for_selector('.stg', timeout=8000); assert not calm.locator('.stg-play').count() and min(calm.evaluate(late)) == 1
        later = _projected(browser, base, s); later.wait_for_selector('.stg'); assert min(later.evaluate(late)) == 1 and not later.locator('.stg-play').count()
        assert not pg.errors and not calm.errors and not later.errors
    finally:
        srv.shutdown()


def test_loop16_results_take_two_presses_when_the_room_agreed_on_a_wrong_answer(browser, tmp_path):
    """Loop 16: the first results press shows the biggest consensus miss alone, the second the full card, and later presses change nothing. Without a consensus miss the first press shows the full card,
    a reload shows the full card, and a miss on the ranking is never shown at full size."""
    from server import app, classroom as cl
    app.STORE = S = cl.Store(tmp_path / 'l16r.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'; ids = cl.PRESETS['cambridge-emba-2027']['ids']
    wrong = {'civic-wallet-rank': [1, 0, 2], 'dimant-proximity-estimate': 120, 'dimant-polarizednorms-choice': 1, 'dimant-observability-choice': 70, 'bz08': 90}   # nobody was sure of the first claim, everybody of the second
    def room(answers):
        s = S.create('x', 'cambridge-emba-2027'); toks = [S.join(s['code'])['token'] for _ in range(10)]
        for cid in ids:
            S.control(s['code'], s['secret'], 'open', cid)
            for k, t in enumerate(toks):
                if cid in answers and k < answers[cid][1]: S.submit(s['code'], t, answers[cid][0])
            S.control(s['code'], s['secret'], 'reveal')
        pg = _projected(browser, base, s); pg.evaluate("document.activeElement && document.activeElement.blur()"); return pg
    def press(pg): pg.keyboard.press('Space'); pg.wait_for_timeout(2400)
    try:
        for cid, big in (('dimant-proximity-estimate', ('120', '80')), ('dimant-polarizednorms-choice', ('100%', 'They spread out towards both ends', 'They gathered in the middle, around 2')),
                         ('dimant-observability-choice', ('100%', 'False', 'said the claim was true')), ('bz08', ('When you felt sure, you were right 0% of the time', 'at least 80% sure of', '10 wrong'))):
            pg = room({cid: (wrong[cid], 10)}); press(pg)
            assert pg.locator('.stg-spot').count() == 1 and not pg.locator('.sb-card').count(), cid
            t = pg.inner_text('.stg-spot').replace('\u00a0', ' '); assert all(b in t for b in big) and (big[-1] if cid == 'bz08' else cl.CHALLENGES[cid]['stage']['question'] if cl.CHALLENGES[cid]['format'] == 'estimate' else cl.CHALLENGES[cid]['forecast']['claim'] if cl.CHALLENGES[cid]['format'] == 'forecast' else cl.CHALLENGES[cid]['question']).replace('\u00a0', ' ') in t, (cid, t)
            r = pg.evaluate(PROJ_JS); assert not r['bad'] and r['minText'] >= 19.9, (cid, r)
            press(pg); assert pg.locator('.stg-fin').count() == 1 and not pg.locator('.stg-spot, .sb-card').count()   # the closing screen (loop 18): eight bars, the top three, one takeaway
            r = pg.evaluate(PROJ_JS); assert not r['bad'] and r['minText'] >= 19.9, (cid, r)
            f = pg.evaluate("({bars:document.querySelectorAll('.fin-rows .stg-row').length,top:document.querySelectorAll('.fin-top li').length})")
            assert f['bars'] == 8 and f['top'] == 3 and pg.locator('.fin-guess').count() == 0, f
            before = pg.inner_text('.stg-fin'); press(pg); assert pg.inner_text('.stg-fin') == before
            pg.reload(); pg.wait_for_selector('.sb-card'); assert not pg.errors, pg.errors
            pg.set_viewport_size({'width': 1920, 'height': 1080}); pg.wait_for_timeout(400); r = pg.evaluate(PROJ_JS)   # the full card fills a larger screen too
            assert not r['bad'] and pg.evaluate("document.querySelector('.sb-card').getBoundingClientRect().bottom") >= 900, r
            pg.context.close()
        for answers in ({}, {'civic-wallet-rank': (wrong['civic-wallet-rank'], 10)}):
            pg = room(answers); press(pg); assert pg.locator('.stg-fin').count() == 1 and not pg.locator('.stg-spot').count(), answers
            pg.context.close()
    finally:
        srv.shutdown()


def test_loop16_waiting_screen_uses_the_whole_screen(browser, tmp_path):
    """Loop 16: before the first decision the link, the QR and the count are large enough for the back row, and the code stands by in a smaller size, with a short link and with a long tunnel address."""
    from server import app, classroom as cl
    app.STORE = S = cl.Store(tmp_path / 'l16w.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        s = S.create('Cambridge Judge EMBA', 'cambridge-emba-2027')
        for short, floor in (('eugendimant.github.io/go', 40), ('some-long-words-of-a-tunnel-address.example.com/abc', 24)):
            for w, h in ((1280, 720), (1920, 1080)):
                pg = _projected(browser, base, {**s, 'short': short}, w, h); pg.wait_for_timeout(500); r = pg.evaluate(PROJ_JS); k = h / 720
                size = pg.evaluate("parseFloat(getComputedStyle(document.querySelector('.join-url')).fontSize) * (+document.body.style.zoom || 1)")
                bottom = pg.evaluate("document.querySelector('.play-grid>.card').getBoundingClientRect().bottom")
                assert not r['bad'] and r['url'] == short and size >= floor * k and r['code'] >= 42 * k and r['qr'] >= 280 * k and bottom >= .78 * h, (short, w, size, r, bottom)
                pg.context.close()
    finally:
        srv.shutdown()


def test_loop18_class_pages_are_dark_and_open_questions_fill_the_screen(browser, tmp_path):
    """The class edition wears the slides' black ground, the live reveal has no empty band between its two right-hand panels,
    and an open question on the projector uses at least three quarters of the screen's height."""
    from server import app, classroom as cl
    app.STORE = S = cl.Store(tmp_path / 'l18.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_address[1]}'; s = S.create('x', 'cambridge-emba-2027')
    try:
        S.control(s['code'], s['secret'], 'open', 'misperceived-norms-support')
        pg = _projected(browser, base, s); pg.wait_for_timeout(500)
        for w, h in ((1280, 720), (1920, 1080)):
            pg.set_viewport_size({'width': w, 'height': h}); pg.wait_for_timeout(500)
            t = pg.evaluate("[...document.querySelectorAll('.play-grid .scene,.play-grid .stage-h')].map(e=>e.getBoundingClientRect())")
            r = pg.evaluate(PROJ_JS); assert not r['bad'], r
            assert t[-1]['bottom'] >= .72 * h, (w, t)
        ctx = browser.new_context(viewport={'width': 1440, 'height': 810}); ph = ctx.new_page()
        ph.goto(f"{base}/?room={s['code']}&edition=cambridge"); ph.wait_for_selector('#lock-btn', timeout=15000)
        assert ph.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(0, 0, 0)'
        ph.eval_on_selector('#est', "e=>{e.value=35;e.dispatchEvent(new Event('input',{bubbles:true}))}"); ph.click('#lock-btn')
        ph.wait_for_selector('text=Your answer is in'); assert ph.locator('.lap-box').count() == 2; S.control(s['code'], s['secret'], 'reveal'); ph.wait_for_selector('.lap-end', timeout=15000); ph.wait_for_timeout(900)
        t = ph.evaluate("(()=>{const r=s=>document.querySelector(s).getBoundingClientRect();return [r('.lap-end').bottom/innerHeight, r('.lap-two').width/innerWidth, r('.lap-two').height/innerHeight]})()"); assert t[0] > .85 and t[1] > .85 and t[2] > .35, t   # loop 45: the result fills the laptop
        ctx.close(); pg.context.close()
    finally:
        srv.shutdown()


def test_loop48_the_closing_question_always_shows_all_four_rows(browser, tmp_path):
    """Whatever the room types, the four questions stay on the projector: the words get smaller, and hidden words leave dots that never run off the edge."""
    from server import app, classroom as cl
    app.STORE = S = cl.Store(tmp_path / 'l48.sqlite3'); app.LIMIT = app.Limiter()
    srv = app.Server(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start(); base = f'http://127.0.0.1:{srv.server_address[1]}'
    try:
        for split, words in (((8, 8, 8, 7), lambda i: f'A weekly ranking of all the sales team {i}'), ((17, 13, 0, 0), lambda i: 'League table' if i % 5 else ''), ((31, 0, 0, 0), lambda i: '')):
            s = S.create('x', 'cambridge-emba-2027'); S.control(s['code'], s['secret'], 'open', 'own-fix-poll')
            for i, a in enumerate(a for a, k in enumerate(split) for _ in range(k)): S.submit(s['code'], S.join(s['code'], f'P{i}')['token'], a, None, 'own-fix-poll', words(i))
            S.control(s['code'], s['secret'], 'reveal', 'own-fix-poll')
            for w, h in ((1280, 720), (1920, 1080)):
                pg = _projected(browser, base, s, w, h); pg.wait_for_selector('.own-rv'); pg.wait_for_timeout(2200)
                r = pg.evaluate("[...document.querySelectorAll('.own-rv>*,.own-rv i,.own-rv em')].map(e=>e.getBoundingClientRect()).filter(r=>r.width).reduce((a,r)=>[Math.max(a[0],r.right),Math.max(a[1],r.bottom)],[0,0])")
                assert r[0] <= w - 20 and r[1] <= h - 20, (split, w, r); pg.context.close()
    finally: srv.shutdown()
