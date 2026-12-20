"""House style for the Cambridge class edition: no semicolons, no em or en dashes, British spelling.
Covers every user-facing text field of the nine decisions, their theme principles and the sequence's own text.
Options are left as published (their wording is part of the answer set), and source titles are verbatim."""
import json, re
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
