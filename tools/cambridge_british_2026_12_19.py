"""House style for the nine decisions of the Cambridge sequence: no semicolons or dashes, British spelling. Re-runnable.

Wording only: no number, option, answer key, source or citation changes. Semicolons become two sentences
(or 'and') with the meaning kept. Spelling: behaviour, centre, neighbour, organisation, towards.
'Polarized' stays where it names the study's own condition (tight, loose and polarized norms, norms24).
Run after tools/cambridge_wording_2026_12_19.py. Prints each change, before and after."""
import json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text())
C = {c['id']: c for c in B['challenges']}
LATER = set(re.findall(r"\('([\w-]+)', '([\w.]+)', '", (ROOT / 'tools/cambridge_review_2026_12_19.py').read_text()))   # fields a later script rewrites in full
IDS = next(p for p in B['presets'] if p['id'] == 'cambridge-emba-2027')['ids']

SENTENCES = [
    ('civic-wallet-rank', 'implication', 'make the owner and the stakes visible; people resist', 'make the owner and the stakes visible. People resist'),
    ('civic-wallet-rank', 'boundary', 'in 355 cities; reporting was measured', 'in 355 cities. Reporting was measured'),
    ('civic-wallet-experts', 'explain', '29% an increase; among 299 laypeople', '29% an increase. Among 299 laypeople'),
    ('civic-wallet-experts', 'boundary', 'US reporting rates; actual behavior came', 'US reporting rates. Actual behaviour came'),
    ('dimant-proximity-estimate', 'scene', 'could see peers’ past choices; another could not.', 'could see peers’ past choices and another could not.'),
    ('dimant-proximity-estimate', 'implication', 'cue among peers; without one, bad examples', 'cue among peers. Without one, bad examples'),
    ('dimant-proximity-estimate', 'boundary', 'with Penn students; proximity was', 'with Penn students. Proximity was'),
    ('dimant-proximity-estimate', 'follow.3.a', 'made good examples spread too; in the 2019 study,', 'made good examples spread too. In the 2019 study,'),
    ('misperceived-norms-support', 'boundary', 'sessions of about 30; beliefs concerned', 'sessions of about 30. Beliefs concerned'),
    ('misperceived-norms-support', 'follow.0.a', 'job-matching service; with the information, 32.0% did.', 'job-matching service. With the information, 32.0% did.'),
    ('misperceived-norms-support', 'follow.2.a', 'than people assume; sharing the measured share', 'than people assume. Sharing the measured share'),
    ('dimant-polarizednorms-choice', 'implication', 'not only the average; a split norm pulls people toward', 'not only the average. A split norm pulls people towards'),
    ('dimant-polarizednorms-choice', 'follow.2.a', 'to nudge behavior; the authors show', 'to nudge behaviour. The authors show'),
    ('biz05', 'follow.0.a', 'visible electricity meters; 287 stayed', 'visible electricity meters, and 287 stayed'),
    ('biz05', 'explain', 'over the longer term; adding a smiley-face', 'over the longer term. Adding a smiley-face'),
    ('bz08', 'boundary', 'over 20 weeks; four control centres', 'over 20 weeks, and four control centres'),
]
# user-facing text fields; options, keys, ids, concept and sources are never touched
FIELDS = ('title', 'scene', 'question', 'answerTitle', 'explain', 'implication', 'boundary', 'follow', 'study', 'chart', 'forecast')
SKIP_KEYS = {'id', 'value', 'answer', 'options', 'tolerance', 'unit', 'source', 'sources'}
SPELL = [(r'\bbehavior', 'behaviour'), (r'\bBehavior', 'Behaviour'), (r'\bcenter(s?)\b', r'centre\1'), (r'\bCenter(s?)\b', r'Centre\1'),
         (r'\bneighbor', 'neighbour'), (r'\bNeighbor', 'Neighbour'), (r'\borganization', 'organisation'), (r'\bOrganization', 'Organisation'),
         (r'\btoward\b', 'towards')]


def get(c, path):
    x = c
    for p in path.split('.'): x = x[int(p)] if p.isdigit() else x[p]
    return x


def put(c, path, v):
    *head, last = path.split('.'); x = c
    for p in head: x = x[int(p)] if p.isdigit() else x[p]
    x[int(last) if last.isdigit() else last] = v


def leaves(x, path):
    if isinstance(x, str): yield path, x
    elif isinstance(x, dict):
        for k, v in x.items():
            if k not in SKIP_KEYS: yield from leaves(v, f'{path}.{k}')
    elif isinstance(x, list):
        for i, v in enumerate(x): yield from leaves(v, f'{path}.{i}')


def british(s):
    for a, b in SPELL: s = re.sub(a, b, s)
    return s

changed = 0
for cid, path, old, new in SENTENCES:   # spelling first, so each edit matches before and after the spelling pass
    raw = get(C[cid], path); cur, old, new = british(raw), british(old), british(new)
    if old in cur:
        put(C[cid], path, cur.replace(old, new, 1)); changed += 1
        print(f'{cid} {path}\n  before: {raw}\n  after:  {get(C[cid], path)}')
    elif new not in cur:
        if (cid, path) in LATER: continue   # rewritten in full by tools/cambridge_review_2026_12_19.py
        raise SystemExit(f'{cid} {path}: neither old nor new text found')

for cid in IDS:
    for f in FIELDS:
        if f not in C[cid]: continue
        for path, cur in list(leaves(C[cid][f], f)):
            new = british(cur)
            if new != cur:
                put(C[cid], path, new); changed += 1
                print(f'{cid} {path}\n  before: {cur}\n  after:  {new}')
# the principle shown with each of these decisions
for t in B['themes']:
    if t['id'] in {C[i]['theme'] for i in IDS}:
        new = british(t['principle'])
        if new != t['principle']:
            print(f'theme {t["id"]} principle\n  before: {t["principle"]}\n  after:  {new}'); t['principle'] = new; changed += 1
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n')
print(changed, 'edits applied')
