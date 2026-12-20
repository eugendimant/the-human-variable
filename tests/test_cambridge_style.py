"""House style for the Cambridge class edition: no semicolons, no em or en dashes, British spelling.
Covers every user-facing text field of the nine decisions, their theme principles and the sequence's own text.
Options are left as published (their wording is part of the answer set), and source titles are verbatim."""
import json, re, shutil, subprocess
import pytest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
B = json.loads((ROOT / 'src/bank.json').read_text())
P = next(p for p in B['presets'] if p['id'] == 'cambridge-emba-2027')
C = {c['id']: c for c in B['challenges']}
FIELDS = ('title', 'scene', 'question', 'answerTitle', 'explain', 'implication', 'boundary', 'follow', 'study', 'chart', 'forecast')
SKIP = {'id', 'value', 'answer', 'options', 'tolerance', 'unit', 'source', 'sources'}
BAD = re.compile(r';|\u2014|\u2013|\b(behavior\w*|centers?|centered|neighbor\w*|programs?|organiz\w*|toward|pickups?|polariz\w*)\b', re.I)


def leaves(x, path):
    if isinstance(x, str): yield path, x
    elif isinstance(x, dict):
        for k, v in x.items():
            if k not in SKIP: yield from leaves(v, f'{path}.{k}')
    elif isinstance(x, list):
        for i, v in enumerate(x): yield from leaves(v, f'{path}.{i}')


def texts():
    for cid in P['ids']:
        for f in FIELDS:
            if f in C[cid]: yield from leaves(C[cid][f], f'{cid}.{f}')
    themes = {C[i]['theme'] for i in P['ids']}
    for t in B['themes']:
        if t['id'] in themes: yield f'theme {t["id"]}', t['principle']
    yield 'sequence title', P['title']; yield 'sequence blurb', P['blurb']


def test_the_rule_catches_what_it_should():
    for s in ('a; b', 'a \u2014 b', '3\u20134', 'behavior', 'Behavioral', 'day-care centers', 'neighborhood', 'program', 'Organizations', 'toward', 'late pickups', 'polarized norms', 'Polarized'):
        assert BAD.search(s), s
    for s in ('behaviour', 'centres', 'centre 1', 'neighbourhood', 'programme', 'organisation', 'towards', 'polarised norms'):
        assert not BAD.search(s), s


def test_class_edition_text_has_no_semicolons_dashes_or_us_spelling():
    bad = [(where, m.group(0), s) for where, s in texts() for m in [BAD.search(s)] if m]
    assert not bad, '\n'.join(f'{w}: {hit!r} in {s}' for w, hit, s in bad)


# Text the room reads on its own screens (phone, join page, projector, console setup) lives in the page scripts, not the bank.
UI_FILES = ('src/app.js', 'src/classroom.js')
GONE = ('not towards a grade', 'participant number, and your name only if', 'count towards the class picture', 'deleted when you end the session', 'Lowest match', 'out of 100 without', 'can fall to \u2212100')


def test_privacy_and_grade_sentences_are_gone_from_the_room_screens():
    src = ''.join((ROOT / f).read_text(encoding='utf-8') for f in UI_FILES)
    assert not [g for g in GONE if g in src], [g for g in GONE if g in src]


def test_the_score_rules_say_one_thing():
    """One plain scale: every score is 0 to 100, and the three places that explain the forecast rule agree."""
    js = (ROOT / 'src/app.js').read_text(encoding='utf-8')
    rule = re.search(r"const SCORE_RULE = '([^']+)'", js).group(1)
    how = re.search(r"if \(f === 'forecast'\) return '([^']+)'", js).group(1)
    for t in (rule, how):
        assert 'scored out of 100' in t.lower() and ('scores 0' in t or 'the less you score' in t) and '\u2212' not in t and '\u2212100' not in t and '-100' not in t, t
        assert not re.search(r'[;\u2014\u2013]', t), t
    assert 'Saying 50% scores 50' in how.replace('saying', 'Saying')
    # loop 5: the join page rule is two sentences and explains the confidence slider in the words a newcomer needs
    assert '50% is a coin flip, 100% is certain' in rule and len(re.findall(r'[.:] ', rule + ' ')) <= 3 and rule.count('. ') == 1, rule


# Loop 9: no "X, not Y" antithesis anywhere the room reads, options included
ANTI = re.compile(r', not |\bnot the same as\b|, rather than |\bnot only\b|\bnot just\b|\bnot a validated\b', re.I)


def test_no_antithesis_in_the_class_decisions_their_options_or_the_room_screens():
    seen = [(w, s) for w, s in texts()] + [(f'{cid}.options.{i}', o) for cid in P['ids'] for i, o in enumerate(C[cid].get('options') or [])]
    bad = [(w, ANTI.search(s).group(0)) for w, s in seen if ANTI.search(s)]
    assert not bad, bad
    for f in ('src/app.js', 'server/tutor.py'):
        src = (ROOT / f).read_text(encoding='utf-8')
        assert 'what happened, not what is right' not in src and 'The study records what happened. What is right is your call.' in src, f
        assert 'not a validated assessment' not in src, f


def test_the_join_and_wait_rule_is_plain_and_keeps_the_scoring_words():
    js = (ROOT / 'src/app.js').read_text(encoding='utf-8')
    rule = re.search(r"const SCORE_RULE = '([^']+)'", js).group(1)
    assert 'the more sure you are and wrong' not in js and 'the surer you are of a wrong answer, the less you score' in rule
    assert '50% is a coin flip, 100% is certain' in rule


def test_d4_says_the_task_in_plain_words_and_the_slider_names_its_unit():
    c = C['misperceived-norms-support']
    assert c['scene'].endswith('Your task is to estimate the share of the men who privately agreed.')
    assert c['scene'].index('guess what share of the other men') < c['scene'].index('Your task')
    assert c['estimate']['label'] == 'Per cent of the men who agreed' and c['estimate']['unit'] == '%'


def test_d8_defines_high_and_low_stakes_once_and_the_options_use_the_words():
    c = C['dimant-deviant-choice']; t = json.dumps(c, ensure_ascii=False)
    assert c['scene'].count('High stakes:') == 1 and c['scene'].count('Low stakes:') == 1
    assert c['options'][0] == 'Fine plus “most others comply”, high stakes' and c['options'][c['answer']] == 'Fine plus “most think it’s right”, low stakes'
    assert 'avoiding the fine cost' not in t and 'avoiding it cost' not in t
    assert '28.7' in c['explain'] and '42.7' in c['explain'] and '36.5' in c['explain'] and '22.2' in c['explain']   # every number kept


# Loop 10: reveal wording that the council could not support, and the room screens' plain labels
def test_d3_reveal_keeps_to_the_papers_own_comparison():
    c = C['dimant-proximity-estimate']; t = c['explain'] + ' ' + c['implication']
    assert 'copied far more' not in t and 'spread faster' not in t
    assert 'seeing peers take from the charity changed donations significantly more than seeing peers give' in c['explain'] and 'can pull harder' in c['implication']   # loop 11: the stored claim (violations significantly larger than compliance), said plainly
    assert not re.search(r'violation|compliance|proximity', t + ' ' + c['boundary'], re.I)


def test_d7_numbers_carry_a_unit_and_the_study_does_not_say_happy():
    c = C['bz08']
    assert c['answerTitle'] == 'At one of six fined centres, late parents a week: 7.25, then 12.5 under the fine, 15.25 after'   # centre 1 of the six fined centres (Table 2: 7.25, 12.5 in weeks 5-16, 15.25)
    assert 'happy' not in c['implication'] and 'happy' not in c['explain']


def test_d1_reveal_keeps_three_countries_and_forty_countries_apart():
    e = C['civic-wallet-rank']['explain']
    assert e.startswith('In the US, UK and Poland pooled') and 'In all 40 countries' in e and 'from 40% to 51%' in e


def test_room_screens_use_plain_labels_loop_10():
    cr = (ROOT / 'src/classroom.js').read_text(encoding='utf-8'); ap = (ROOT / 'src/app.js').read_text(encoding='utf-8')
    assert 'Students join on their phones' not in cr and 'Participants join on a laptop or phone with a code.' in cr
    assert 'scored decisions revealed' in cr and 'sq.q.length} revealed' not in cr   # "of 8" counts the scored decisions, the polls are counted apart
    assert 'A match is the study’s answer, its order or a figure in the range shown.' in cr
    assert 'data-act="join">Join a class</button>' in ap and ">${st.fcTouched ? sure + '%' : '?'}<" not in ap
    for src in (cr, ap):
        assert 'Changes in both directions cancel in the totals' in src
    assert not re.search(r"join\('; '\)", cr), 'a visible list joined with semicolons'   # the solo game's tutor citation (app.js) matches server/tutor.py and is not a Cambridge screen


# Loop 11
def test_d8_stem_cannot_score_a_chance_difference_as_wrong():
    c = C['dimant-deviant-choice']
    assert 'clearly raised the share sent back' in c['question'] and c['options'][c['answer']] == 'Fine plus “most think it’s right”, low stakes'
    assert 'The small fine alone gave 36.8%, no increase.' in c['explain']


def test_d5_title_frames_the_choice_and_the_faq_states_what_the_shift_is():
    assert C['dimant-polarizednorms-choice']['title'] == 'Two camps: what do people do?'
    f = {x['q']: x['a'] for x in C['mm-class-dilemma-ai-poll']['follow']}
    assert 'What does the room’s shift show?' in f and not re.search(r'prove|cannot|does not|illustration|chance', f['What does the room’s shift show?'])


def test_d1_reveal_shows_no_average_place_and_no_jargon():
    for name in ('app.js', 'classroom.js'):
        src = (ROOT / 'src' / name).read_text(encoding='utf-8')
        assert 'neighbouring pair' not in src and 'changed the starting order by more than one swap' in src, name
    cr = (ROOT / 'src/classroom.js').read_text(encoding='utf-8'); ap = (ROOT / 'src/app.js').read_text(encoding='utf-8')
    assert 'Room’s average place' not in cr and 'class="rp-room"' not in cr and 'average place for each' not in ap and 'Number(mp[i])' not in ap


def test_results_wording_loop_11():
    cr = (ROOT / 'src/classroom.js').read_text(encoding='utf-8'); ap = (ROOT / 'src/app.js').read_text(encoding='utf-8')
    assert 'After the scripted message in the second brakes-fail poll, ' in cr and 'After the AI message' not in cr
    assert '<span class="sb-take-k">Closing line</span>' in cr and 'Takeaway</span>' not in cr
    assert 'The average counts part credit' in ap
    assert "'an answer agreed with the study'" in cr and 'your answer agreed' not in cr
    assert 'data-act="join">Join a class</button>' in ap and 'btn-quiet btn-lg" data-act="join"' not in ap and 'Start playing opens solo practice.' in cr


@pytest.mark.skipif(not shutil.which('node'), reason='node not installed')
def test_chance_note_states_each_kind_in_a_full_sequence():
    src = (ROOT / 'src/classroom.js').read_text(encoding='utf-8')
    fn = re.search(r'^function chanceNote\(sb\) \{.*?^\}', src, re.M | re.S).group(0)
    js = fn + """
const mk = (id, c) => [id, c];
const BY = { r: { format: 'rank', options: ['a', 'b', 'c'] }, m: { format: 'multi', options: ['a', 'b', 'c', 'd'], multiAnswers: [0, 3] }, t: { format: 'forecast', options: [] }, o: { format: 'choice', options: ['a', 'b', 'c', 'd'] }, e: { format: 'estimate', options: [], estimate: { min: 0, max: 100, target: 20, tolerance: 4 } } };
const note = ids => chanceNote({ decisions: ids.map(id => ({ id })) });
console.log(JSON.stringify([note(['r', 'm', 't', 'o', 'e']), note(['o']), note(['r']), note(['m'])]));"""
    out = json.loads(subprocess.run(['node', '-e', js], capture_output=True, text=True, check=True).stdout)
    assert out[0] == 'Guessing alone would match about 1 in 2 on true or false, 1 in 4 on four options and 1 in 6 on a ranking or picking two.', out[0]
    assert len(out[0].split()) <= 30
    assert out[1] == 'Guessing alone would match about 1 in 4 on four options.' and out[2].endswith('1 in 6 on a ranking.') and out[3].endswith('1 in 6 on picking two.')
