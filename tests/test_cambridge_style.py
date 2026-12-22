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
FIELDS = ('title', 'scene', 'question', 'answerTitle', 'explain', 'implication', 'boundary', 'follow', 'study', 'chart', 'forecast', 'stage')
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
    assert 'scored out of 100' in rule.lower()
    for t in (rule, how):
        assert ('scores 0' in t or 'the less you score' in t) and '\u2212' not in t and '\u2212100' not in t and '-100' not in t, t
        assert not re.search(r'[;\u2014\u2013]', t), t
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
    assert c['question'] == 'What share of the men privately agreed?' and c['stage']['question'].endswith('allowed to work outside the home?') and 'whether women should be allowed to work outside the home' in c['scene'] and 'guess what share of the other men' in c['scene']   # loop 24: the scene names what was agreed, the results screen has no scene and asks in full
    assert c['estimate']['label'] == 'Men who agreed' and c['estimate']['unit'] == '%'


def test_d8_defines_high_and_low_stakes_once_and_the_options_use_the_words():
    c = C['dimant-deviant-choice']; t = json.dumps(c, ensure_ascii=False)
    assert c['scene'].count('Sending back enough, called complying, was cheap in some rounds and costly in others.') == 1 and 'stakes' not in c['scene'] + ' '.join(c['options']) + c['answerTitle'] + c['explain']   # loop 22: the options say cheap or costly, so nobody carries a definition
    assert c['options'][0] == 'Fine plus “most others comply”, when complying was costly' and c['options'][c['answer']] == 'Fine plus “most think it’s right”, when complying was cheap'
    assert 'avoiding the fine cost' not in t and 'avoiding it cost' not in t
    assert '28.7' in c['explain'] and '42.7' in c['explain']   # the costly case is on the slide that follows


# Loop 10: reveal wording that the council could not support, and the room screens' plain labels
def test_d3_reveal_keeps_to_the_papers_own_comparison():
    c = C['dimant-proximity-estimate']; t = c['explain'] + ' ' + c['implication']
    assert 'copied far more' not in t and 'spread faster' not in t
    assert 'seeing peers take from the charity changed donations significantly more than seeing peers give' in c['explain'] and 'bad examples pulled harder than good ones' in c['implication']   # loop 11: the stored claim (violations significantly larger than compliance), said plainly
    assert not re.search(r'violation|compliance|proximity', t + ' ' + c['boundary'], re.I)


def test_d7_numbers_carry_a_unit_and_the_study_does_not_say_happy():
    c = C['bz08']
    assert c['answerTitle'] == 'Late collections rose with the fine and stayed high after it ended' and c['forecast']['truth'] is False   # loop 19: a true claim on a familiar study needed no judgement
    assert c['chart']['values'] == [7.25, 12.5, 15.25]   # centre 1 of the six fined centres (Table 2, late-coming parents)
    assert 'late parents a week' not in c['answerTitle'] and c['chart']['note'].startswith('Late parents per week')
    assert 'happy' not in c['implication'] and 'happy' not in c['explain']


def test_d1_reveal_keeps_three_countries_and_forty_countries_apart():
    e = C['civic-wallet-rank']['explain']
    assert e.startswith('In the US, UK and Poland pooled') and 'Across all 40 countries together' in e and 'from 40% to 51%' in e


def test_room_screens_use_plain_labels_loop_10():
    cr = (ROOT / 'src/classroom.js').read_text(encoding='utf-8'); ap = (ROOT / 'src/app.js').read_text(encoding='utf-8')
    assert 'Students join on their phones' not in cr and 'Participants join on a laptop or phone with a code.' in cr
    assert 'scored decisions revealed' in cr and 'sq.q.length} revealed' not in cr   # "of 8" counts the scored decisions, the polls are counted apart
    assert 'A match is the study’s answer, its order or a figure in the range shown.' in cr
    assert 'data-act="join">Join a class</button>' in ap and ">${st.fcTouched ? sure + '%' : '?'}<" not in ap
    for src in (cr, ap):
        assert 'Some people moved the other way, so the totals change by less than the number who changed.' in src and 'cancel in the totals' not in src   # loop 14: true whenever it shows
    assert not re.search(r"join\('; '\)", cr), 'a visible list joined with semicolons'   # the solo game's tutor citation (app.js) matches server/tutor.py and is not a Cambridge screen


# Loop 11
def test_d8_stem_cannot_score_a_chance_difference_as_wrong():
    c = C['dimant-deviant-choice']
    assert 'clearly raised the share sent back' in c['question'] and c['options'][c['answer']] == 'Fine plus “most think it’s right”, when complying was cheap'
    assert c['explain'].endswith('No other option clearly raised it.')


def test_d5_title_frames_the_choice_and_the_faq_states_what_the_shift_is():
    assert C['dimant-polarizednorms-choice']['title'] == 'Seeing two camps'
    f = {x['q']: x['a'] for x in C['mm-class-dilemma-ai-poll']['follow']}
    assert 'What does the room’s shift show?' in f and not re.search(r'prove|cannot|does not|illustration|chance', f['What does the room’s shift show?'])


def test_d1_reveal_shows_no_average_place_and_no_jargon():
    for name in ('app.js', 'classroom.js'):
        src = (ROOT / 'src' / name).read_text(encoding='utf-8')
        assert 'neighbouring pair' not in src and 'more than one swap' not in src.replace('// How many', '') and 'close to the starting order' not in src and 'movedLine' not in src, name   # loop 14: no starting-order line on any screen
    cr = (ROOT / 'src/classroom.js').read_text(encoding='utf-8'); ap = (ROOT / 'src/app.js').read_text(encoding='utf-8')
    assert 'Room’s average place' not in cr and 'class="rp-room"' not in cr and 'average place for each' not in ap and 'Number(mp[i])' not in ap


def test_results_wording_loop_11():
    cr = (ROOT / 'src/classroom.js').read_text(encoding='utf-8'); ap = (ROOT / 'src/app.js').read_text(encoding='utf-8')
    assert 'After the scripted message in the second brakes-fail poll, ' in cr and 'After the AI message' not in cr
    assert '<span class="sb-take-k">Takeaway</span>' in cr and 'Closing line' not in cr and '<strong><span class="sb-take-k">' not in cr   # loop 12: the deck's word, and the text directly in the block
    assert 'Partly right answers also earn points.' not in ap
    assert "'an answer agreed with the study'" in cr and 'your answer agreed' not in cr
    assert 'data-act="join">Join a class</button>' in ap and 'btn-quiet btn-lg" data-act="join"' not in ap and 'Start playing opens solo practice.' not in cr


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


# Loop 12
def test_d4_names_the_information_group_in_one_phrase_everywhere():
    phrase = 'In the group that received the information, the sign-up rate went up to 32.0 per cent.'
    hits = [(cid, f['q']) for cid, c in C.items() for f in c.get('follow', []) if '32.0' in f['a']]
    assert hits and all(phrase in f['a'] and 'In the control condition, 23.5 per cent of participants preferred to sign their wives up' in f['a'] and 'job-matching' not in f['a'] and 'true figure' not in f['a']
                        for c in C.values() for f in c.get('follow', []) if '32.0' in f['a'])
    assert 'job-matching' not in json.dumps(B, ensure_ascii=False)


def test_d6_reveal_says_what_happened_to_heavy_users_with_the_stored_numbers():
    e = C['biz05']['explain']
    assert 'Heavy users who also got the sad face cut their use from 20.62 to 19.39.' in e and 'did not raise their use: 22.32 kWh a day before and 21.29 weeks later' in e
    ev = json.loads((ROOT / 'src/evidence.json').read_text(encoding='utf-8'))['biz05']
    assert any('baseline M = 22.32' in x.get('quote', '') and 'longer-term M = 21.29' in x.get('quote', '') and 'n.s.' in x['quote'] for x in ev)


def test_d6_lock_hint_counts_the_picks_and_d5_options_are_named_by_words_on_the_projector():
    ap = (ROOT / 'src/app.js').read_text(encoding='utf-8'); cr = (ROOT / 'src/classroom.js').read_text(encoding='utf-8')
    assert "'Choose one more'" in ap and "'Choose two'" in ap
    assert 'const lab = (x, k) => c.permuted ? x.t' in cr and cr.count('`${k + 1}. ${x.t}`') == 1
    assert all(C[i].get('permuted') for i in ('dimant-polarizednorms-choice', 'biz05', 'dimant-deviant-choice'))


def test_m2_says_which_number_counts_what():
    e = C['mm-class-dilemma-ai-poll']['explain']; m1 = C['mm-class-dilemma-poll']['explain']
    assert 'from the platform’s 40 million decisions' in e
    assert '40 million decisions' in m1 and 'over 2.3 million people in 233 countries and territories' in m1


def test_results_headline_claims_a_match_only_where_every_decision_has_answers():
    cr = (ROOT / 'src/classroom.js').read_text(encoding='utf-8')
    assert 'd.share != null && d.share > 0' in cr and 'allMatch ?' in cr


def test_the_options_of_the_ten_items_keep_british_spelling():
    bad = [(cid, o) for cid in P['ids'] for o in C[cid].get('options') or [] if BAD.search(o)]
    assert not bad, bad


# ---- loop 14 (2026-12-21) ----
def test_loop14_d4_follow_up_matches_the_stored_p3010_quote_and_d3_names_the_baseball_question():
    quote = next(q['quote'] for q in json.loads((ROOT / 'src/evidence.json').read_text(encoding='utf-8'))['misperceived-norms-action'] if 'p. 3010' in q['location'])
    assert 'prefer to sign up their wives for the job service as opposed to taking the gift card payment' in quote
    want = 'In the control condition, 23.5 per cent of participants preferred to sign their wives up for the job service rather than take a gift card payment.'
    for cid in ('misperceived-norms-support', 'misperceived-norms-action'):
        a = C[cid]['follow'][0]['a']; assert a.startswith(want) and 'chose to sign' not in a and 'went up to 32.0 per cent.' in a, (cid, a)
    d3 = C['dimant-proximity-estimate']['implication']
    assert 'who got a baseball question right' in d3 and 'quiz answer' not in d3
    assert 'baseball' in C['dimant-proximity-estimate']['boundary']


def test_loop14_d8_message_alone_sentence_rests_on_the_abstract_and_d6_keeps_every_figure():
    ev = json.loads((ROOT / 'src/evidence.json').read_text(encoding='utf-8'))['dimant-deviant-choice']
    assert any('in isolation, neither weak punishment nor empirical/normative information increase' in q['quote'] for q in ev)
    di = C['dimant-deviant-choice']['implication']; assert 'neither a small fine nor a message alone made people send back more' in di and di.endswith('Test a message before you pair it with a fine.') and 'raised the share sent back from 28.7% to 42.7%' in C['dimant-deviant-choice']['explain']
    e, i = C['biz05']['explain'], C['biz05']['implication']
    for figure in ('290 households', 'San Marcos, California', '20.62 to 19.39', 'sad face'): assert figure in e, figure
    assert 'less than average' in i and 'sign of approval' in i and 'pilot it first' in i and len(e.split()) + len(i.split()) <= 115


def test_loop14_launch_notes_give_only_the_pinned_archive_address():
    t = (ROOT / 'docs/CAMBRIDGE_LAUNCH.md').read_text(encoding='utf-8')
    assert 'archive/<hash>.zip' in t and 'Download ZIP' not in t and 'green' not in t and 'Build 106 ' in t and (ROOT / 'VERSION').read_text().strip() == "106"


def test_loop15_server_name_cap_strips_a_dangling_hyphen_and_the_instructions_name_late_joiners():
    from server import classroom as cl
    assert cl.clean_name('Dr Elizabeth Fitzgerald-Whitmore') == 'Dr Elizabeth\u2026'
    assert cl.clean_name('Alexandria Montgomery-Rowlands-Smith') == 'Alexandria\u2026'
    assert cl.clean_name('W' * 24) == 'W' * 24 and cl.clean_name('M' * 40) == 'M' * 24 + '\u2026'
    assert cl.clean_name('Anna-Maria Wolfgang-Smithson-') .endswith('\u2026') and '-\u2026' not in cl.clean_name('Wolfgang Schmidt-Habsburg-Lorraine III Esq')
    assert len(cl.clean_name('x' * 100000)) == 25
    assert 'Participant N unless they set a name there' in (ROOT / 'docs/CAMBRIDGE_LAUNCH.md').read_text(encoding='utf-8')
    js, cjs = (ROOT / 'src/app.js').read_text(encoding='utf-8'), (ROOT / 'src/classroom.js').read_text(encoding='utf-8')
    assert 'maxlength="24"' not in js and 'Top three: most decisions answered, then average' in cjs and 'average score per answered decision' not in cjs
    assert 'Moral Machine polls</span>' in cjs


def test_loop16_the_projector_stage_uses_only_what_the_decision_already_says():
    """Every number on a study panel is already in the decision's chart or explanation, and every takeaway word is in its implication (joining words aside)."""
    loose = {'and', 'a', 'then', 'the'}
    for cid in P['ids']:
        c = C[cid]; st = c['stage']; words = lambda t: set(re.findall(r'[a-z’]+', t.lower()))
        assert words(st['takeaway']) <= words(c['implication']) | loose, (cid, words(st['takeaway']) - words(c['implication']))
        assert not st['takeaway'] or st['takeaway'].endswith('.') and st['takeaway'].count('.') == 1   # an empty one: the slide that follows draws the lesson
        for g in st.get('groups', []):
            for label, v, *_ in g['rows']:
                vals = (c.get('chart') or {}).get('values', []); rises = {round(b - a, 2) for a, b in zip(vals, vals[1:])}   # loop 25: D6 shows the rise between two chart values
                assert v in vals or v in rises or f'{v}%' in c['explain'], (cid, label, v)
        if 'note' in st: assert st['note'] in c['explain']
    from server import classroom as cl
    assert all('stage' not in cl.public_challenge(cl.CHALLENGES[cid]) for cid in P['ids'])   # it carries the answer, so it stays off the wire until the reveal
