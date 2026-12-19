"""Wording-only edits to the nine decisions of the Cambridge sequence (council round 2, 2026-12-19). Idempotent.

No number, citation, option, key or source changes. Each edit replaces one exact string inside one field;
an edit whose old text is gone and whose new text is present is skipped, any other mismatch stops the script.
Terms defined in place: ECUs (now "points"), trustees, stakes, the safe middle option, variance.
Wallet items say "reported to the owner", the measure the study used (cohn19, Fig. 2 legend).
The open-dashboard reveal states the two comparisons behind 20% and 21.9 (prox22, PDF pages 3 and 6)."""
import json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text())
C = {c['id']: c for c in B['challenges']}
LATER = set(re.findall(r"\('([\w-]+)', '([\w.]+)', '", (ROOT / 'tools/cambridge_review_2026_12_19.py').read_text()))   # fields a later script rewrites in full

EDITS = [
    # civic-wallet-rank
    ('civic-wallet-rank', 'answerTitle', 'More money, more wallets returned', 'More money, more wallets reported to the owner'),
    ('civic-wallet-rank', 'boundary', 'return was measured by owner emails.', 'reporting was measured by emails to the owner.'),
    # civic-wallet-experts
    ('civic-wallet-experts', 'scene', 'would change US return rates.', 'would change how often US wallets were reported to the owner.'),
    ('civic-wallet-experts', 'forecast.claim', 'predicted that return rates would rise', 'predicted that reporting rates would rise'),
    ('civic-wallet-experts', 'implication',
     'Pilot honesty controls before scaling them; expert intuition about how people respond to temptation got the direction wrong here.',
     'Pilot honesty controls before scaling them. Most economists did not foresee the rise, although their miscalibration was less severe than that of laypeople.'),
    ('civic-wallet-experts', 'boundary', 'Predictions were for US return rates;', 'Predictions were for US reporting rates;'),
    # dimant-proximity-estimate: points, not ECUs, and which comparison each number is
    ('dimant-proximity-estimate', 'explain',
     'With observation alone, participants took 21.9 ECUs more than in the earlier part of the experiment, and donations fell by about 20% against no observation.',
     'Against a group that saw no one’s choices, donations fell by about 20%. Against their own choices in the earlier part of the experiment, people who saw peers took 21.9 points more from the charity (points were the game’s money).'),
    ('dimant-proximity-estimate', 'follow.0.a', 'extra taking fell to 7.5 ECUs, and seeing peers give raised donations by about 0.20 ECU per ECU given.',
     'extra taking fell to 7.5 points, and seeing peers give raised donations by about 0.20 points per point given.'),
    ('dimant-proximity-estimate', 'follow.1.a', 'each ECU a peer took cut a participant’s own donation by about 0.24 ECU.',
     'each point a peer took cut a participant’s own donation by about 0.24 points.'),
    # dimant-polarizednorms-choice: the safe middle option and variance
    ('dimant-polarizednorms-choice', 'scene', 'or split into two extreme camps.',
     'or split into two extreme camps. Each player could contribute zero to four, and two was the safe middle option, the one choice with no risk from what the other player did.'),
    ('dimant-polarizednorms-choice', 'explain', 'far more dispersed contributions than a tight norm (variance 2.68 against 1.26).',
     'far more spread-out contributions than a tight norm (a spread, measured as variance, of 2.68 against 1.26).'),
    ('dimant-polarizednorms-choice', 'explain', 'contributed more than the risk-free two.', 'contributed more than the safe middle option of two.'),
    ('dimant-polarizednorms-choice', 'follow.0.a', 'Tight means low variance in others’ behavior, loose means high variance,',
     'Tight means others’ choices sat close together, loose means they were widely spread,'),
    ('dimant-polarizednorms-choice', 'chart.note', 'Variance of contributions after seeing others’ choices.',
     'Spread of contributions (variance) after seeing others’ choices.'),
    # dimant-deviant-choice: trustees and stakes
    ('dimant-deviant-choice', 'explain', 'raised trustees’ returns to 42.7%, against 28.7% at baseline, when stakes were low.',
     'raised the share that trustees, the players who had received money, sent back to 42.7%, against 28.7% at baseline, when stakes were low and complying cost them little.'),
    ('dimant-deviant-choice', 'explain', 'At high stakes, punishment plus empirical information cut returns to 22.2% versus 36.5%.',
     'At high stakes, where complying cost more, punishment plus information on what most others do cut returns to 22.2% versus 36.5%.'),
]

def get(c, path):
    x = c
    for p in path.split('.'): x = x[int(p)] if p.isdigit() else x[p]
    return x

def put(c, path, v):
    *head, last = path.split('.'); x = c
    for p in head: x = x[int(p)] if p.isdigit() else x[p]
    x[int(last) if last.isdigit() else last] = v

changed = 0
for cid, path, old, new in EDITS:
    cur = get(C[cid], path)
    if new in cur or new.rstrip(';') in cur: continue   # the house-style script later turns a closing semicolon into a full stop
    if old in cur:
        put(C[cid], path, cur.replace(old, new, 1)); changed += 1
        print(f'{cid} {path}\n  before: {cur}\n  after:  {get(C[cid], path)}')
    else:
        if (cid, path) in LATER: continue   # rewritten in full by tools/cambridge_review_2026_12_19.py
        raise SystemExit(f'{cid} {path}: neither old nor new text found')
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n')
print(changed, 'edits applied')
