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
BAD = re.compile(r';|\u2014|\u2013|\b(behavior\w*|centers?|centered|neighbor\w*|programs?|organiz\w*|toward|day-care|pickups?)\b', re.I)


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
    for s in ('a; b', 'a \u2014 b', '3\u20134', 'behavior', 'Behavioral', 'day-care centers', 'neighborhood', 'program', 'Organizations', 'toward', 'late pickups', 'day-care'):
        assert BAD.search(s), s
    for s in ('behaviour', 'centres', 'centre 1', 'neighbourhood', 'programme', 'organisation', 'towards', 'polarized norms'):
        assert not BAD.search(s), s


def test_class_edition_text_has_no_semicolons_dashes_or_us_spelling():
    bad = [(where, m.group(0), s) for where, s in texts() for m in [BAD.search(s)] if m]
    assert not bad, '\n'.join(f'{w}: {hit!r} in {s}' for w, hit, s in bad)
