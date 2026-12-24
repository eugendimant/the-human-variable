"""Content gates: schema per format, source integrity, verification status, writing rules."""
import json, re, subprocess, sys
import pytest
from conftest import BANK, ROOT

C = BANK['challenges']; S = BANK['sources']
LIVE = [c for c in C if all(S[s]['verification']['status'] != 'quarantined' for s in c['sources'])]
FORMATS = {'choice', 'causal', 'multi', 'estimate', 'forecast', 'rank', 'allocate', 'delegate', 'poll'}
TRACKS = {'AI × Business', 'Business', 'Culture & Society', 'Judgment'}
# Phrases that read as generated filler. Extend when a new one is found (gate, not a style note).
BANNED = re.compile(r"\b(delve|crucial|landscape|game[- ]changer|in today's|it is important to note|it's important to note|unlock|leverage|harness|navigate the|tapestry|revolutioni[sz]e|seamless(ly)?|cutting[- ]edge|robust insights?)\b|—", re.I)

def test_counts_and_ids():
    assert len(LIVE) >= 60
    ids = [c['id'] for c in C]; assert len(ids) == len(set(ids))
    assert TRACKS <= {c['track'] for c in LIVE}

def test_every_format_present():
    assert FORMATS <= {c['format'] for c in LIVE}, FORMATS - {c['format'] for c in LIVE}

@pytest.mark.parametrize('c', C, ids=lambda c: c['id'])
def test_schema(c):
    for k in ('id', 'track', 'concept', 'title', 'scene', 'question', 'answerTitle', 'explain', 'implication', 'boundary', 'sources', 'follow', 'format'):
        assert c.get(k), f'missing {k}'
    assert c['track'] in TRACKS and c['format'] in FORMATS
    assert len(c['follow']) >= 3 and all(f['q'].strip() and f['a'].strip() for f in c['follow'])
    f = c['format']
    if f in ('choice', 'causal', 'multi', 'rank', 'allocate', 'poll'): assert len(c['options']) >= 2
    if f == 'poll': assert c.get('classOnly') is True and 'answer' not in c and c.get('compare', c['id']) in {x['id'] for x in C}   # a class poll has no key and runs only in a live class
    if f in ('choice', 'causal'): assert isinstance(c['answer'], int) and 0 <= c['answer'] < len(c['options'])
    if f == 'causal' and 'dag' in c:
        ids = {n['id'] for n in c['dag']['nodes']}; assert all(a in ids and b in ids for a, b, *_ in c['dag']['edges'])
    if f == 'multi':
        a = c['multiAnswers']; assert len(set(a)) == len(a) == 2 and all(0 <= i < len(c['options']) for i in a)
    if f == 'estimate':
        e = c['estimate']; assert e['min'] <= e['target'] <= e['max'] and e['tolerance'] > 0 and e['label']
    if f == 'forecast': assert isinstance(c['forecast']['truth'], bool) and len(c['forecast']['claim']) > 10
    if f == 'rank': assert sorted(c['rankAnswer']) == list(range(len(c['options']))) and c['rankLabel']
    if f == 'allocate':
        a = c['allocate']; assert len(a['values']) == len(c['options']) and a['total'] % a.get('step', 10) == 0
    if f == 'delegate':
        d = c['delegate']; assert len(d['tasks']) >= 2 and all(0 <= t['answer'] < len(d['choices']) and t['why'] for t in d['tasks'])
    if 'chart' in c: assert len(c['chart']['labels']) == len(c['chart']['values']) and c['chart'].get('note')
    if 'case' in c: assert 1 <= c['case']['step'] <= c['case']['of']

def test_cases_complete():
    cases = {}
    for c in C:
        if 'case' in c: cases.setdefault(c['case']['id'], []).append(c['case'])
    for cid, steps in cases.items():
        assert sorted(s['step'] for s in steps) == list(range(1, steps[0]['of'] + 1)), cid

def test_sources_verified_and_referenced():
    used = {s for c in C for s in c['sources']}
    assert used <= set(S)
    for sid, s in S.items():
        assert s['kind'] in ('peer-reviewed', 'scholarly-book'), sid
        assert re.match(r'^10\.\d{4,9}/\S+$', s['doi']) or s['kind'] == 'scholarly-book', sid
        assert s['url'].startswith('https://'), sid
        v = s['verification']; assert v['status'] in ('verified_full_text', 'verified_accepted_manuscript', 'verified_published_excerpts', 'verified_abstract', 'quarantined') and v['checked'], sid
        assert s.get('year') and s.get('venue') and s.get('takeaway'), sid
    assert not (set(S) - used), f'unused sources: {set(S) - used}'

def test_no_generated_filler():
    hits = []
    for c in C:
        for k in ('title', 'scene', 'question', 'answerTitle', 'explain', 'implication', 'boundary'):
            if BANNED.search(c[k]): hits.append((c['id'], k, BANNED.search(c[k]).group(0)))
        for f in c['follow']:
            if BANNED.search(f['q'] + ' ' + f['a']): hits.append((c['id'], 'follow', BANNED.search(f['q'] + f['a']).group(0)))
    assert not hits, hits

def test_banned_gate_fires():
    assert BANNED.search('We delve into the landscape') and BANNED.search('a — b') and not BANNED.search('A plain sentence.')

def test_short_copy():
    long = [(c['id'], k, len(c[k].split())) for c in LIVE for k, n in (('question', 22), ('scene', 55), ('answerTitle', 18)) if len(c[k].split()) > n]
    assert not long, long

def test_no_script_markup():
    blob = json.dumps(BANK)
    assert not re.search(r'<script|javascript:|onerror=', blob, re.I)

def test_built_page_current():
    r = subprocess.run([sys.executable, str(ROOT / 'src' / 'build.py'), '--check'], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout

def test_followups_add_information():
    """A follow-up must not repeat text already on the reveal screen (implication, boundary, explain)."""
    dup = [(c['id'], f['q']) for c in LIVE for f in c['follow'] if f['a'].strip() in (c['implication'].strip(), c['boundary'].strip(), c['explain'].strip())]
    assert not dup, dup

def test_followup_questions_unique_per_item():
    for c in LIVE:
        qs = [f['q'].lower() for f in c['follow']]; assert len(set(qs)) == len(qs), c['id']

def _correct(c):
    return set(c['multiAnswers']) if c['format'] == 'multi' else {c['answer']}

def test_correct_option_is_not_usually_the_longest():
    """Review 2, M9: the longest option should not be a reliable cue (chance is about 1 in 3)."""
    items = [c for c in LIVE if c['format'] in ('choice', 'causal')]
    hits = [c['id'] for c in items if max(range(len(c['options'])), key=lambda i: len(c['options'][i])) in _correct(c)]
    assert len(hits) <= 0.35 * len(items), hits
    multi = [c for c in LIVE if c['format'] == 'multi']
    top2 = [c['id'] for c in multi if set(sorted(range(len(c['options'])), key=lambda i: -len(c['options'][i]))[:2]) == _correct(c)]
    assert not top2, top2

ABSOLUTE = re.compile(r"\b(always|never|only|completely|entirely|nothing)\b", re.I)
def test_distractors_avoid_absolute_words():
    """Review 2, M9: absolute words mark a distractor as wrong without thought."""
    bad = [(c['id'], o) for c in LIVE if c['format'] in ('choice', 'multi', 'causal')
           for i, o in enumerate(c['options']) if i not in _correct(c) and ABSOLUTE.search(o)]
    assert not bad, bad

def test_gates_fire():
    assert ABSOLUTE.search('The algorithm only beat strangers')

COMPARATIVE = re.compile(r"\b(more|less|fewer|higher|lower|larger|smaller|greater|stronger|weaker|better|worse|\w+er than)\b", re.I)
def _comparative_rates(items):
    k = [bool(COMPARATIVE.search(o)) for c in items for i, o in enumerate(c['options']) if i in _correct(c)]
    d = [bool(COMPARATIVE.search(o)) for c in items for i, o in enumerate(c['options']) if i not in _correct(c)]
    return sum(k) / max(1, len(k)), sum(d) / max(1, len(d))

def test_comparative_words_do_not_mark_the_keyed_option():
    """Review 40: a comparative word ("more", "lower") must not be a cue to the keyed option.
    Its rate among keyed options stays within 12 points of its rate among distractors."""
    k, d = _comparative_rates([c for c in LIVE if c['format'] in ('choice', 'multi', 'causal')])
    assert abs(k - d) <= 0.12, (round(k, 3), round(d, 3))

def test_comparative_gate_fires():
    fake = [{'options': ['It was higher', 'It stayed flat', 'It fell to zero', 'No change'], 'answer': 0, 'format': 'choice'}] * 5
    k, d = _comparative_rates(fake)
    assert k - d > 0.12

def test_titles_do_not_state_the_finding():
    """Review 2, M8: titles show before play, so they must not contain the answer's key words."""
    bad = []
    for c in LIVE:
        t = set(re.findall(r"[a-z]{5,}", c['title'].lower()))
        a = set(re.findall(r"[a-z]{5,}", c['answerTitle'].lower()))
        if t & a & {'backfired', 'surprise', 'wasn', 'worth', 'spared', 'unequal', 'fails', 'failed', 'failure', 'beats', 'doubled', 'halved'}: bad.append(c['id'])
        if re.search(r"backfire|wasn.t there|not spared|beats|fails", c['title'], re.I): bad.append(c['id'])
    assert not bad, bad

def test_doc_counts_current():
    sys.path.insert(0, str(ROOT / 'tools')); import sync_doc_counts
    assert not sync_doc_counts.apply(check=True), 'run python tools/sync_doc_counts.py'

def _js_score(c, r):
    out = subprocess.run(['node', '-e', f"const S=require('./src/scoring.js');console.log(JSON.stringify(S.score({json.dumps(c)},{json.dumps(r)})))"], cwd=ROOT, capture_output=True, text=True)
    return json.loads(out.stdout)['score']

def test_midpoint_guess_scores_at_most_half():
    """Review 3, M5: the untouched middle of an estimate axis must not be a winning strategy."""
    from server import scoring
    bad = [(c['id'], round(scoring.score(c, (c['estimate']['min'] + c['estimate']['max']) / 2)['score'], 2)) for c in LIVE if c['format'] == 'estimate'
           if scoring.score(c, (c['estimate']['min'] + c['estimate']['max']) / 2)['score'] > 0.5]
    assert not bad, bad

def test_bank_order_does_not_carry_the_answer():
    """Review 3, M2: answer indices spread across positions; no rank item is stored in answer order."""
    from collections import Counter
    ch = [c['answer'] for c in LIVE if c['format'] in ('choice', 'causal')]
    top = Counter(ch).most_common(1)[0][1]; assert top <= 0.45 * len(ch), Counter(ch)
    assert not [c['id'] for c in LIVE if c['format'] == 'rank' and c['rankAnswer'] == list(range(len(c['options'])))]
    assert sum(1 for c in LIVE if c['format'] == 'multi' and c['multiAnswers'] == [0, 1]) <= 0.4 * sum(1 for c in LIVE if c['format'] == 'multi')

NEG_SCOPE = re.compile(r"\b(were|was) not (tested|studied)\b|\bdoes not\b|\bdo not\b|, not\b|\bnot (a|an|the|every|whether|modern|random)\b|\btests no\b", re.I)
def test_boundaries_state_scope_positively():
    """Review 3, minor 4 and CONTENT_GUIDE: a boundary says what the study covers."""
    assert not [c['id'] for c in LIVE if NEG_SCOPE.search(c['boundary'])]
    assert NEG_SCOPE.search('long-run use was not studied')

def test_no_working_paper_material_in_decisions():
    """Review 4, M2: decisions draw on versions of record only."""
    bad = [c['id'] for c in LIVE if re.search(r'\b(working[- ]paper|preprint|SSRN|NBER)\b', json.dumps(c, ensure_ascii=False), re.I)]
    assert not bad, bad

def _nums(t):
    return set(re.findall(r'\d+(?:\.\d+)?%|\d+\.\d+|\d{2,}(?:,\d{3})*', t))

def test_paths_do_not_leak_later_answers():
    """Review 4, M1: an item's key numbers must not appear in the reveal of an earlier item on the same path."""
    by = {c['id']: c for c in LIVE}; bad = []
    for p in BANK['paths']:
        ids = [i for i in p['ids'] if i in by]
        for j, cj in enumerate(ids):
            c = by[cj]; key = _nums(c['answerTitle'])
            if c['format'] == 'estimate': key |= {f"{c['estimate']['target']:g}"}
            for ci in ids[:j]:
                e = by[ci]; text = ' '.join([e['explain'], e['implication'], e['answerTitle'], (e.get('chart') or {}).get('note', '')] + [f['a'] for f in e['follow']] + [t.get('why', '') for t in (e.get('delegate') or {}).get('tasks', [])])
                hit = {k for k in key if re.search(r'(?<![\d.])' + re.escape(k) + r'(?![\d])', text)}
                if hit: bad.append((p['id'], ci, '->', cj, sorted(hit)))
    assert not bad, bad

def test_evidence_comes_from_versions_of_record():
    ev = json.loads((ROOT / 'src/evidence.json').read_text())
    bad = [(k, q['location'][:40]) for k, qs in ev.items() for q in qs if re.search(r'\b(NBER|working paper|SSRN|arXiv)\b', q.get('location', ''), re.I) and 'design details only' not in q.get('location', '')]
    assert not bad, bad[:5]

# Explanations without a number: full text not readable, so the abstract-level statement stands (docs/audit/explain_rewrites_2026_10_31.json).
NO_NUMBER = {'social10', 'ai12', 'biz02', 'biz08', 'social04', 'social14', 'social20', 'axb11', 'axb12', 'bz14', 'bz16', 'axe08', 'axe09', 'axf04', 'own-fix-poll', 'room-mirror-poll'}
GENERIC = re.compile(r"\b(research (highlights|documents|shows)|experiments link|the study found|studies show)\b", re.I)
def test_explanations_carry_the_key_number():
    """Review 4, M7: the main teaching sentence states the result with its number, in plain words."""
    assert not [c['id'] for c in LIVE if not re.search(r'\d', c['explain']) and c['id'] not in NO_NUMBER]
    assert not [c['id'] for c in LIVE if GENERIC.search(c['explain'])]
    assert GENERIC.search('Medical-AI resistance research highlights concerns')

QUALIFIERS = re.compile(r"\b(simply|clearly|closely|reliably|substantially|dramatically|strongly|vastly|about equally)\b", re.I)
def test_forecast_claims_are_neutral():
    """Review 5, M6: strong qualifiers must not mark false claims."""
    assert not [c['id'] for c in LIVE if c['format'] == 'forecast' and QUALIFIERS.search(c['forecast']['claim'])]

def test_pick_two_has_four_options():
    """Review 5, minor 1: with three options one correct pick forces the other."""
    assert not [c['id'] for c in LIVE if c['format'] == 'multi' and len(c['options']) < 4]

def test_no_constant_guess_pays_across_estimates():
    """Review 6, M3: one 'typical effect' guess on every estimate must not earn a good average."""
    from server import scoring
    E = [c for c in LIVE if c['format'] == 'estimate']
    best = max(sum(scoring.score(c, min(max(x, c['estimate']['min']), c['estimate']['max']))['score'] for c in E) / len(E) for x in range(-50, 501))
    assert best <= 0.35, best

def _reveal_text(e):
    ch = e.get('chart') or {}
    return ' '.join([e['explain'], e['implication'], e['answerTitle'], ch.get('note', ''), ' '.join(map(str, ch.get('values', [])))] + [f['a'] for f in e['follow']] + [t.get('why', '') for t in (e.get('delegate') or {}).get('tasks', [])])

def test_siblings_do_not_leak_each_other():
    """Review 7, minor 3: decisions built on the same paper can meet in any round, so neither reveal may carry the other's key number."""
    bad = []
    for c in LIVE:
        key = _nums(c['answerTitle']) | ({f"{c['estimate']['target']:g}"} if c['format'] == 'estimate' else set())
        for e in LIVE:
            if e['id'] == c['id'] or not set(e['sources']) & set(c['sources']) or (c.get('case') and e.get('case')): continue
            hit = {k for k in key if re.search(r'(?<![\d.])' + re.escape(k) + r'(?![\d])', _reveal_text(e))}
            if hit: bad.append((e['id'], '->', c['id'], sorted(hit)))
    assert not bad, bad

def test_allocate_even_split_is_not_a_hit():
    """Review 7, M2: an allocation item must reward a prediction, not a hedge."""
    from server import scoring
    for c in LIVE:
        if c['format'] != 'allocate': continue
        n = len(c['options']); t = c['allocate']['total']
        assert scoring.score(c, [t // n] * (n - 1) + [t - t // n * (n - 1)])['score'] <= 0.6, c['id']

def test_evidence_entries_are_verbatim():
    """Review 7, M3: evidence entries are quotes from published texts, not paraphrases or summaries."""
    ev = json.loads((ROOT / 'src/evidence.json').read_text())
    weak = re.compile(r'paraphrase|as recorded|audit summary|fetch[- ]tool|as extracted|rendering|condensed|summari[sz]ed|transcribed|new_sources', re.I)
    live = {c['id'] for c in LIVE}
    bad = [k for k, qs in ev.items() if k in live for q in qs if weak.search(q.get('location', '') + ' ' + q.get('quote', q.get('printed', '')))]
    assert not bad, sorted(set(bad))

def test_no_fixed_slider_position_pays():
    """Review 8, M2: one position along the axis (say a quarter of the way) must not pay across estimates."""
    from server import scoring
    E = [c for c in LIVE if c['format'] == 'estimate']
    best = max(sum(scoring.score(c, c['estimate']['min'] + f / 100 * (c['estimate']['max'] - c['estimate']['min']))['score'] for c in E) / len(E) for f in range(101))
    assert best <= 0.35, best

def test_causal_labels_do_not_name_the_answer():
    """Review 8, M4: a node label visible before the reveal must not repeat the correct option's key words."""
    stop = {'which', 'their', 'there', 'other', 'about', 'people', 'model', 'beliefs', 'belief'}
    bad = []
    for c in LIVE:
        if c['format'] != 'causal' or 'dag' not in c: continue
        ans = {w for w in re.findall(r'[a-z]{5,}', c['options'][c['answer']].lower())} - stop
        vis = {w for n in c['dag']['nodes'] if not n.get('mask') for w in re.findall(r'[a-z]{5,}', n['label'].lower())}
        if ans & vis: bad.append((c['id'], sorted(ans & vis)))
    assert not bad, bad

WORDS = {'four hundred fifty-seven': 457, 'eighty-five': 85, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10, 'half': 50, 'third': 33}
def _quote_has(n, qnums, qtext):
    v = float(n); d = len(n.split('.')[1]) if '.' in n else 0
    for q in qnums:
        q = abs(q)
        if round(q, d) == v or round(q * 100, d) == v or round(q / 100, d) == v or round(q, 0) == v: return True
    return any(w in qtext and WORDS[w] == v for w in WORDS)

def test_every_explained_number_is_quoted():
    """Review 9, M1: numbers in explanations and answer titles appear in that decision's evidence quotes
    (allowing rounding, percent versus share, and number words)."""
    ev = json.loads((ROOT / 'src/evidence.json').read_text()); bad = []
    for c in LIVE:
        if c.get('own'): continue   # the closing question reports no study
        qtext = ' '.join(q.get('quote', q.get('printed', '')) for q in ev.get(c['id'], [])).lower().replace(',', '')   # prose quotes and values as printed
        qtext = qtext.replace('\u2212', '-')
        qnums = [float(x) for x in re.findall(r'(?<![\w.])-?\.?\d+(?:\.\d+)?', qtext) if x not in ('-', '.')]
        qnums += [abs(x) for x in qnums]   # a value written with a true minus sign in the text is checked by its magnitude (review 24)
        txt = ' '.join([c['explain'], c['answerTitle'], c.get('scene', ''), c['boundary']] + [f['a'] for f in c.get('follow', [])] + [str(v) for v in c.get('chart', {}).get('values', [])]).replace(',', '')   # follow-ups (review 11), charts, scenes and scope lines (review 17)
        txt = re.sub(r'401\(k\)|\bweeks? \d+', ' ', txt)
        txt = re.sub(r'\b(Stud(y|ies)|Experiments?|GPT|DALL-E|Midjourney v|Fortune|Firefly|Imagen)[- ]?\d+[a-z]?(\s*(to|and|-)\s*\d+[a-z]?)?', ' ', txt)  # names, not results
        for n in re.findall(r'(?<![\w.-])\d+(?:\.\d+)?', txt):
            if re.fullmatch(r'(19|20)\d\d', n): continue
            if not _quote_has(n, qnums, qtext): bad.append((c['id'], n))
    assert not [c['id'] for c in LIVE if not ev.get(c['id']) and not c.get('own')]
    assert not bad, bad


def test_no_rehosted_or_working_paper_links_in_provenance():
    """Provenance links point to publishers, authors, institutions or indexes, never to third-party re-hosts or working papers."""
    import re
    bad = [k for k, s in BANK['sources'].items() if re.search(r'gwern\.net|rivista\.ai|scispace\.com|hods\.org|mattalldian\.com|econreadinggroup|cesifo1_wp|/wp\d|workingpaper', s.get('verification', {}).get('text_url', ''), re.I)]
    assert not bad, bad


def test_quotes_do_not_stop_mid_sentence():
    """Review 11, M2: a quote cut off before the number it should support (", with GPT only producing") passes a number gate but misleads."""
    ev = json.loads((ROOT / 'src/evidence.json').read_text())
    bad = [(k, q['quote'][-40:]) for k, qs in ev.items() if isinstance(qs, list) for q in qs if 'quote' in q
           and re.search(r'\b(with|the|a|an|of|and|by|for|producing|than|was|were)$', q['quote'].strip().rstrip(',;:').lower())]
    assert not bad, bad


def test_page_code_states_no_finding():
    """Review 11, M3: page code must not hard-code a decision's result (the home card once said 'graders rated the work 18% better')."""
    js = (ROOT / 'src/app.js').read_text() + (ROOT / 'src/classroom.js').read_text(); bad = []
    for c in LIVE:
        for n in re.findall(r'(\d+(?:\.\d+)?)%', c['explain'] + ' ' + c['answerTitle']):
            if n not in ('0', '50', '100') and re.search(r'(?<![\d.])' + re.escape(n) + r'%', js): bad.append((c['id'], n))
        bad += [(c['id'], c['answerTitle']) for _ in [0] if c['answerTitle'] in js]
    assert not bad, bad


def test_absolute_words_are_not_a_free_tell():
    """Review 12: keyed options rarely use absolute or null wording, so such distractors stay few."""
    R = re.compile(r'\b(all|always|never|every|none|equally|neither|no)\b', re.I)
    bad = [(c['id'], o) for c in LIVE if c['format'] in ('choice', 'causal') for i, o in enumerate(c['options']) if i != c['answer'] and R.search(o)]
    assert len(bad) <= 3, bad

def test_evidence_entries_are_clean():
    """Review 12: every quote names one of its decision's sources, and no processing note poses as a quote."""
    ev = json.loads((ROOT / 'src/evidence.json').read_text()); C = {c['id']: c for c in LIVE}; bad = []
    for k, qs in ev.items():
        if not isinstance(qs, list) or k not in C: continue
        bad += [(k, q.get('quote', q.get('printed', ''))[:40]) for q in qs if q.get('source') not in C[k]['sources'] or ('quote' in q) == ('printed' in q)
                or ('printed' in q and not re.search(r'Table|Fig', q.get('location', '') + q['printed']))   # review 15: printed values name their table or figure
                or re.search(r'extracted text|rendered as|values below|^PMC\d+|^PubMed \d+|^DOI:|^OCR |^Studies? \d\w*$|^Experiment \d\w*$', q.get('quote', q.get('printed', '')), re.I)]   # review 14: annotations are not evidence
    assert not bad, bad


def test_random_slider_guess_earns_little():
    """Review 15, m3: an axis whose top sits just above the answer lets a random guess score well."""
    from server import scoring
    bad = []
    for c in LIVE:
        if c['format'] != 'estimate': continue
        e = c['estimate']; xs = [e['min'] + (e['max'] - e['min']) * k / 200 for k in range(201)]
        m = sum(scoring.score(c, x)['score'] for x in xs) / len(xs)
        if m > 0.3: bad.append((c['id'], round(m, 2)))
    assert not bad, bad


def test_forecast_wording_does_not_predict_truth():
    """Review 16, minor 1: a rule like 'negative wording means true' must not beat guessing."""
    N = re.compile(r'\b(no|not|none|fewer|less|lower|missed|cut|reduced|failed|without|never)\b', re.I)
    P = re.compile(r'\b(raised|raise|more|increased|improved|beat|higher|further|rose|stronger|strong)\b', re.I)   # review 18: positive verbs too
    F = [c for c in LIVE if c['format'] == 'forecast']
    cls = lambda c: 'n' if N.search(c['forecast']['claim']) else 'p' if P.search(c['forecast']['claim']) else 'o'
    best = 0
    for pn in range(0, 101, 5):
        for pp in range(0, 101, 5):
            for po in range(0, 101, 5):
                pm = {'n': pn, 'p': pp, 'o': po}
                s = sum(1 - 2 * (pm[cls(c)] / 100 - (1 if c['forecast']['truth'] else 0)) ** 2 for c in F) / len(F)
                best = max(best, s)
    assert best <= 0.55, round(best, 3)   # 0.5 is guessing


def test_paths_mix_true_and_false_forecasts():
    """Review 17, minor 5: inside a path with two or more forecasts, 'always true' must not be a strategy."""
    C = {c['id']: c for c in LIVE}; bad = []
    for p in BANK['paths']:
        t = [C[i]['forecast']['truth'] for i in p['ids'] if i in C and C[i]['format'] == 'forecast']
        if len(t) >= 2 and len(set(t)) < 2: bad.append((p['id'], t))
    assert not bad, bad


def test_estimate_baseline_is_current():
    """Reviews 20 and 23: the estimate skill baseline is the best bank-wide average of any no-information strategy
    (one constant value, one slider position, a random position), so no blind strategy earns skill and every correct answer earns full credit."""
    from server import scoring
    E = [c for c in LIVE if c['format'] == 'estimate']
    sc = lambda c, x: scoring.score(c, min(max(x, c['estimate']['min']), c['estimate']['max']))['score']
    fixed = max(sum(sc(c, c['estimate']['min'] + f / 100 * (c['estimate']['max'] - c['estimate']['min'])) for c in E) / len(E) for f in range(101))
    const = max(sum(sc(c, v) for c in E) / len(E) for v in range(-50, 501))
    base = float(re.search(r'EST_BASE = ([\d.]+)', (ROOT / 'src/scoring.js').read_text()).group(1))
    assert max(fixed, const) <= base + 0.005 and base - max(fixed, const) <= 0.03, (fixed, const, base)


def test_streamlit_tutor_holds_siblings():
    """Review 20, minor 6: the Streamlit tutor holds same-paper siblings of an open decision, as the server does."""
    t = (ROOT / 'thv_streamlit/tutor_page.py').read_text()
    assert re.search(r"any\(srcs\(i\) & srcs\(h\) for h in held\)", t)


def test_estimate_scene_numbers_sit_outside_the_band():
    """Review 20, minor 2 (class): no number printed in the scene, question, label or study line lands inside the target band."""
    bad = []
    for c in LIVE:
        if c['format'] != 'estimate': continue
        e = c['estimate']; n = (c.get('study') or {}).get('n') or ''
        shown = n if not re.match(r'(none|not (stated|confirmed)|multiple studies|studies\b)', n, re.I) and not any(abs(float(m) - e['target']) <= e['tolerance'] for m in re.findall(r'-?\d+(?:\.\d+)?', n.replace(',', ''))) else ''   # mirrors sampleLine() in src/app.js (audit 37)
        txt = ' '.join([c.get('scene', ''), c['question'], e.get('label', ''), shown]).replace(',', '')
        bad += [(c['id'], m) for m in re.findall(r'-?\d+(?:\.\d+)?', txt) if abs(float(m) - e['target']) <= e['tolerance']]
    assert not bad, bad


def test_review21_baselines_and_calibration_events():
    """Review 21, minors 6 and 7: delegate baseline is the best constant routing; allocate calibration scores the event it states."""
    import subprocess, json as _j
    js = r"""const S=require('./src/scoring.js'); const B=require('./src/bank.json'); const out={};
      for (const c of B.challenges) if (c.format==='delegate' && !c.retired) { const T=c.delegate.tasks; let best=0; c.delegate.choices.forEach((_,j)=>{ best=Math.max(best, S.score(c, T.map(()=>j)).score) }); out[c.id]=[S.baseline(c), best] }
      const a=B.challenges.find(c=>c.format==='allocate'&&!c.retired), bi=(a.allocate.best||[a.allocate.values.indexOf(Math.max(...a.allocate.values))])[0], n=a.options.length;
      const r=a.options.map((_,i)=> i===bi ? 40 : 0); const rest=60/(n-1); a.options.forEach((_,i)=>{ if(i!==bi) r[i]=Math.floor(rest) }); r[bi]+=100-r.reduce((x,y)=>x+y,0);
      const sc=S.score(a,r); out.alloc=[S.toCalibrationRecord(a,{format:'allocate',response:r,correct:sc.correct}).outcome, sc.correct]; console.log(JSON.stringify(out))"""
    out = _j.loads(subprocess.run(['node', '-e', js], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
    alloc = out.pop('alloc')
    for cid, (base, best) in out.items(): assert abs(base - best) < 1e-9, (cid, base, best)
    assert alloc[0] == 1, alloc   # top weight on the best option counts as a hit for calibration even when the verdict wants half the points


def test_estimates_never_score_a_null_contrast():
    """Review 22, M2: an estimate whose finding is a non-significant difference teaches false precision; such items are forecasts."""
    bad = [c['id'] for c in LIVE if c['format'] == 'estimate' and re.search(r'not (statistically )?significant|no (clear|significant) (gain|difference|effect)|P = \.[1-9]', c['explain'] + ' ' + c['answerTitle'])]
    assert not bad, bad


def test_claim_length_does_not_predict_truth():
    """Review 22, minor 11: claims above and below the median length are true at similar rates."""
    import statistics
    F = [c for c in LIVE if c['format'] == 'forecast']; m = statistics.median(len(c['forecast']['claim']) for c in F)
    rate = lambda xs: sum(c['forecast']['truth'] for c in xs) / len(xs)
    lo = [c for c in F if len(c['forecast']['claim']) <= m]; hi = [c for c in F if len(c['forecast']['claim']) > m]
    assert abs(rate(lo) - rate(hi)) <= 0.2, (rate(lo), rate(hi))


def test_no_item_baseline_swallows_correct_answers():
    """Review 23, M1: a baseline at or near 1 would give a correct answer zero skill."""
    import subprocess, json as _j
    js = "const S=require('./src/scoring.js'),B=require('./src/bank.json');console.log(JSON.stringify(B.challenges.filter(c=>!c.retired).map(c=>[c.id,S.baseline(c)]).filter(x=>x[1]>=0.9)))"
    assert _j.loads(subprocess.run(['node', '-e', js], cwd=ROOT, capture_output=True, text=True, check=True).stdout) == []


def test_no_stock_phrasing_in_any_content_string():
    """Review 23, minor 2 and rule 24: no stock phrasing anywhere in the bank's text, whichever decision a lint run happens to sample."""
    rx = re.compile(r"\b(not just|isn['’]t just|more than just|unlock|seamless|elevate|dive into|game[- ]changer|empower|supercharge|revolutioni[sz]e|cutting[- ]edge|harness the power)\b", re.I)
    def walk(x, path):
        if isinstance(x, str): return [(path, x[:60])] if rx.search(x) else []
        if isinstance(x, dict): return [h for k, v in x.items() for h in walk(v, path + '.' + k)]
        if isinstance(x, list): return [h for i, v in enumerate(x) for h in walk(v, path + f'[{i}]')]
        return []
    hits = walk([c for c in LIVE], 'bank') + walk(BANK.get('themes', []), 'themes') + walk(BANK.get('paths', []), 'paths')
    assert not hits, hits[:10]


def _css_duplicate_selectors(path):
    css = re.sub(r'/\*.*?\*/', '', path.read_text(), flags=re.S); depth = 0; buf = ''; top = []
    for ch in css:
        if ch == '{':
            if depth == 0: top.append(buf.strip())
            depth += 1; buf = ''
        elif ch == '}': depth -= 1; buf = ''
        elif depth == 0: buf += ch
    from collections import Counter
    n = Counter(re.sub(r'\s+', ' ', x.strip()) for s in top if s and not s.startswith('@') for x in s.split(','))
    return {k: v for k, v in n.items() if v > 1}


def test_css_overrides_do_not_grow():
    """Invariant I3 (review 22, M1): a fix edits a component's one rule; it never stacks a new override block.
    The count of selectors defined in more than one top-level rule may only go down (ratchet)."""
    dup = _css_duplicate_selectors(ROOT / 'src/app.css')
    assert len(dup) <= 40, sorted(dup)


def test_options_unique_and_keyed_texts_pinned():
    """Invariant I11 (audit 28, B1): options are unique, and a reorder never changes which text is keyed or which options exist.
    tests/keyed_options.json pins both; a deliberate content change updates the pin in the same commit."""
    pin = json.loads((ROOT / 'tests/keyed_options.json').read_text()); bad = []
    for c in BANK['challenges']:
        if c['format'] not in ('choice', 'causal', 'multi'): continue
        if len(set(c['options'])) != len(c['options']): bad.append((c['id'], 'duplicate option'))
        keyed = sorted(c['options'][i] for i in (c['multiAnswers'] if c['format'] == 'multi' else [c['answer']]))
        p = pin.get(c['id'])
        if p is None: bad.append((c['id'], 'not pinned'))
        elif p['keyed'] != keyed or p['options'] != sorted(c['options']): bad.append((c['id'], 'keyed text or option set changed'))
    assert not bad, bad


def test_option_form_is_not_a_clue():
    """Review 24, minor 6: picking the only option written in two parts (", and", ";", ", but", "not") gains little over chance."""
    two = lambda o: bool(re.search(r', and |; |\bnot\b|, but ', o))
    exp = chance = 0
    for c in LIVE:
        if c['format'] not in ('choice', 'causal'): continue
        T = [i for i, o in enumerate(c['options']) if two(o)]; pool = T or list(range(len(c['options'])))
        exp += (c['answer'] in pool) / len(pool); chance += 1 / len(c['options'])
    assert exp - chance <= 1.5, (round(exp, 1), round(chance, 1))


def test_page_scripts_parse():
    """Every page script parses, so a syntax slip fails here in a second instead of as a wall of browser timeouts (iteration 29)."""
    for f in sorted((ROOT / 'src').glob('*.js')):
        r = subprocess.run(['node', '--check', str(f)], capture_output=True, text=True)
        assert r.returncode == 0, (f.name, r.stderr[-400:])


def test_follow_ups_do_not_name_other_items_authors():
    """Review 25, minor 1: a follow-up that names another live item's authors tends to state that item's answer; neither is allowed."""
    import unicodedata
    S = BANK['sources']
    surn = lambda sid: {w for w in re.findall(r'[A-Za-z]+', unicodedata.normalize('NFKD', S[sid]['authors']).encode('ascii', 'ignore').decode()) if len(w) >= 4 and w[0].isupper() and w not in ('With', 'Others')}
    own = {c['id']: set().union(*[surn(s) for s in c['sources'] if s in S]) for c in LIVE}
    bad = []
    for c in LIVE:
        for f in c.get('follow', []):
            for e in LIVE:
                if e['id'] == c['id'] or set(e['sources']) & set(c['sources']): continue
                hit = {w for w in own[e['id']] - own[c['id']] if re.search(r'\b' + w + r'\b', f['a'])}
                if hit: bad.append((c['id'], e['id'], sorted(hit)))
    assert not bad, bad


def test_player_text_uses_curly_quotes():
    """Review 27, m9: player-facing strings use curly double quotes; evidence quotes stay verbatim."""
    def walk(o, key=''):
        if isinstance(o, dict):
            for k, v in o.items():
                if k != 'quote': yield from walk(v, k)
        elif isinstance(o, list):
            for v in o: yield from walk(v, key)
        elif isinstance(o, str): yield o
    bad = [(c['id'], s[:60]) for c in LIVE for s in walk(c) if '"' in s or "'" in s]   # straight apostrophes too (review 28)
    assert not bad, bad[:5]


def test_no_middle_dot_strings_in_shipped_text():
    """Review 27, m4 (rule 22, RULE G): no 'A · B' strings in pages, Streamlit or server copy."""
    files = list((ROOT / 'src').glob('*.js')) + list((ROOT / 'src').glob('*.html')) + list((ROOT / 'thv_streamlit').glob('*.py')) + list((ROOT / 'server').glob('*.py'))
    bad = [f.name for f in files if '·' in f.read_text()]
    assert not bad, bad


def test_streamlit_font_matches_the_game():
    """Review 27, o2: the class pages use the game's own typeface, served from static/; the copy must not drift."""
    assert (ROOT / 'static/schibsted-grotesk-latin-wght-normal.woff2').read_bytes() == (ROOT / 'src/fonts/schibsted-grotesk-latin-wght-normal.woff2').read_bytes()
    cfg = (ROOT / '.streamlit/config.toml').read_text()
    assert 'enableStaticServing = true' in cfg and 'app/static/schibsted-grotesk-latin-wght-normal.woff2' in cfg


def test_causal_links_are_long_and_clear_of_other_pills():
    """Review 29, m1: on the reveal every link runs at least 50 units between its pills, wide and on the phone's top-to-bottom layout and crosses no third pill, at both canvas widths (mirrors dag() in src/app.js)."""
    import math
    bad = []
    for c in LIVE:
        d = c.get('dag')
        if not d: continue
        xs = [n['x'] for n in d['nodes']]; ys = [n['y'] for n in d['nodes']]; x0, x1, y0 = min(xs), max(xs), min(ys)
        y1 = max(ys); cols = sorted(set(xs))
        for W in (360, 700):
            if W == 700: N = {n['id']: (70 + (n['x'] - x0) * (W - 140) / (x1 - x0) if x1 > x0 else W / 2, 40 + (n['y'] - y0) * 1.5) for n in d['nodes']}
            else: N = {n['id']: (n.get('px', 70 + (n['y'] - y0) * (W - 140) / (y1 - y0) if y1 > y0 else W / 2), n.get('py', 40 + cols.index(n['x']) * 125)) for n in d['nodes']}   # phones: columns become rows
            for e in d['edges']:
                (ax, ay), (bx, by) = N[e[0]], N[e[1]]; L = math.hypot(bx - ax, by - ay); ux, uy = (bx - ax) / L, (by - ay) / L
                t = min(76 / abs(ux) if abs(ux) > 1e-9 else 1e9, 34 / abs(uy) if abs(uy) > 1e-9 else 1e9)
                if L - 2 * t < 50: bad.append((c['id'], W, e[:2], round(L - 2 * t)))   # three columns of 140-wide pills leave little room on a phone
                p, q = (ax + ux * t, ay + uy * t), (bx - ux * t, by - uy * t)
                for k, (nx, ny) in N.items():
                    if k in e[:2]: continue
                    if any(abs(p[0] + (q[0] - p[0]) * s / 60 - nx) < 70 and abs(p[1] + (q[1] - p[1]) * s / 60 - ny) < 24 for s in range(1, 60)): bad.append((c['id'], W, e[:2], 'crosses ' + k))
    assert not bad, bad


def test_pick_two_keys_are_not_the_two_shortest_or_longest():
    """Review 30, m13: picking the two shortest options earned +0.18 skill; at most one pick-two may be solved by length either way."""
    short, long_ = [], []
    for c in LIVE:
        if c['format'] != 'multi': continue
        o, k = c['options'], set(c['multiAnswers']); by = sorted(range(len(o)), key=lambda i: len(o[i]))
        if set(by[:2]) == k: short.append(c['id'])
        if set(by[-2:]) == k: long_.append(c['id'])
    assert len(short) <= 1 and len(long_) <= 1, (short, long_)


def test_percent_numbers_are_quoted_as_percents():
    """Review 31, m1: a percentage in player text must match a number in the item's quotes that is not a count or a duration ("3%" passed on "3–15 months")."""
    ev = json.loads((ROOT / 'src/evidence.json').read_text()); bad = []
    for c in LIVE:
        q = ' '.join(x.get('quote', x.get('printed', '')) for x in ev.get(c['id'], [])).lower().replace(',', '').replace('−', '-')
        UNIT = r'(?:[-\u2013]\d+(?:\.\d+)?)?\s*(?:months?|years?|weeks?|days?|hours?|minutes?|seconds?|participants|people|subjects|respondents|students|workers|households|countries|cities|experiments|studies)\b'
        pcts = [abs(float(m.group(1))) for m in re.finditer(r'(?<![\w.])(-?\d+(?:\.\d+)?)', q) if not re.match(UNIT, q[m.end():]) and not re.search(r'(\bn\s*=|sample of|\bz\s*=|\bp\s*[<=>]|\b[rt]\(\d*\)\s*=|\b(19|20)$)\s*$', q[max(0, m.start() - 14):m.start()]) and not re.fullmatch(r'(19|20)\d\d', m.group(1))]   # not a count, duration, sample size, test statistic or year (audit 40)
        pcts += [abs(float(x)) * 100 for x in re.findall(r'(?<![\d.])(0?\.\d+)', q)]   # shares written as decimals
        text = ' '.join([c.get('explain', ''), c.get('answerTitle', '')] + [f['a'] for f in c.get('follow', [])]).replace(',', '').replace('−', '-')
        for n in re.findall(r'(-?\d+(?:\.\d+)?)\s*%', text):
            v = abs(float(n))
            if not any(abs(p - v) <= 0.5 or round(p) == round(v) for p in pcts): bad.append((c['id'], n + '%'))
    assert not bad, bad


def test_no_statistical_notation_in_player_text():
    """Review 31 m11 and review 32 m2: z, P, g, d, D, r, t values and standard errors stay in the Source tab; player text says it in words."""
    R = re.compile(r'\b[pPgdDrztnN]\s*[=<>]\s*[-−.\d]|standard errors?\b|\bSDs?\b|\bt\(\d|\bn\.s\.')   # review 33 m2: sample sizes, n.s. and t values too
    bad = []
    for c in LIVE:
        for k in ('explain', 'answerTitle', 'scene', 'implication', 'question'):
            if R.search(c.get(k, '')): bad.append((c['id'], k))
        bad += [(c['id'], 'follow: ' + f['q']) for f in c.get('follow', []) if R.search(f['a'])]
        ch = c.get('chart') or {}; extra = [ch.get('unit', ''), ch.get('note', '')] + list(c.get('rankValues') or []) + list((c.get('allocate') or {}).get('valueLabels') or [])
        bad += [(c['id'], 'chart: ' + x) for x in extra if R.search(str(x))]
    assert not bad, bad


def test_no_journal_headers_in_quotes():
    """Review 31 m2 and review 32 m3: a running header or copyright line is not evidence."""
    ev = json.loads((ROOT / 'src/evidence.json').read_text())
    bad = [(cid, q.get('quote', '')[:60]) for cid, qs in ev.items() for q in qs if re.search(r'©|\bvol\.\s*\d+.*\bpp\.\s*\d|INFORMS\b', q.get('quote', ''))]
    assert not bad, bad


def test_page_never_calls_the_toast_element():
    """Review 41 Major: `toast` is the #toast element; messages go through notice(). A call to toast() throws inside the poll."""
    src = (ROOT / 'src/app.js').read_text()
    assert not re.search(r"(?<![\w.'#\"])toast\(", src)
    assert re.search(r"(?<![\w.'#\"])toast\(", "if (x) toast('closed')")   # the detector fires


def test_loop5_cambridge_wording():
    """Loop 5: D1 says 'reported', D3 points at no deck, D4's title cannot be read as the 87% guessing 63 and its second tick is in the evidence,
    D5's four options are four different answers, D8 names who gets the money, the waiting blurb names no later decision."""
    C = {c['id']: c for c in BANK['challenges']}; ev = json.loads((ROOT / 'src/evidence.json').read_text())
    assert C['civic-wallet-rank']['question'] == 'Rank the wallets from most to least often reported to the owner.'
    assert 'contacted' not in json.dumps(C['civic-wallet-rank'])
    d3 = C['dimant-proximity-estimate']; assert 'deck' not in d3['explain'].lower() and 'game’s money' not in d3['explain'] and 'about 20 per cent lower than in the group that saw no choices' in d3['explain']
    d4 = C['misperceived-norms-support']; also = d4['estimate']['also']
    assert also['value'] == 63 and also['label'] == 'The men’s own guess, 63%' and any('63 percent' in q['quote'] for q in ev['misperceived-norms-support']), also
    assert 'guessed that only 63% of peers' not in d4['answerTitle'] and '87% of the men agreed' in d4['answerTitle']
    assert 'also' not in __import__('server.classroom', fromlist=['x']).public_challenge(d4)['estimate']   # the men's guess names the answer's neighbour: it travels with the evidence only
    o = C['dimant-polarizednorms-choice']['options']; assert len(set(o)) == 4 and 'Close to the average of what they saw' not in o and 'Much as they did after a tight norm' not in o
    d8 = C['dimant-deviant-choice']; assert d8['question'] == 'What clearly raised the share sent back?' and 'combination' not in d8['question']   # loop 6: the question names its baseline and 'investor' in d8['scene']
    blurb = BANK['presets'][0]['blurb'].lower()
    assert not re.search(r'dashboard|backfire|energy|electric|fine|riyadh|day-care', blurb) and 'not scored' in blurb   # D6 (electricity) and D7 (late fines) are not named


def test_loop5_room_text_uses_one_word_for_the_act_of_answering():
    """Loop 5: 'decisions' on the join page, phone, console and projector. No 'forecast', 'predict' or 'call' names the act of answering in room screens."""
    app = (ROOT / 'src/app.js').read_text(); cls = (ROOT / 'src/classroom.js').read_text()
    for needle in ('Lock my forecast', 'Make your call', 'You predict,', 'Your call', 'tap Join a class', 'No call yet'):
        assert needle not in app + cls, needle
    assert "forecast: 'forecast'" not in app


def test_the_pages_sent_out_carry_no_working_notes():
    import sys; sys.path.insert(0, str(ROOT / 'src')); import build
    for f in ('index.html', 'classroom.html'):
        t = (ROOT / f).read_text(encoding='utf-8'); assert not re.search(r'council|\bloop \d|\(owner|<!--', t, re.I), f
    assert build.bare("a='//x';/* n */b=/[/]\\/*/g;// n\nc=`/*k*/${d/*n*/}//k`") == "a='//x'; b=/[/]\\/*/g;\nc=`/*k*/${d }//k`"
