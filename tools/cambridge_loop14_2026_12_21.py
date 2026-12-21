"""Loop 14 council fixes to the Cambridge decisions (2026-12-21). Idempotent: each edit sets one field to its new text.
Only facts already in src/evidence.json are used.

D4: the follow-up now says what evidence.json p. 3010 says ("prefer to sign up their wives for the job service as opposed to taking the gift card payment").
D3: the implication names the baseball question, as the boundary and the follow-ups already do.
D8: one clause for the "Norm message alone" option, from the abstract: "in isolation, neither weak punishment nor empirical/normative information increase prosocial, reciprocal behavior".
    It replaces the implication's second sentence (the low-stakes rise, which the explanation above it already states) so the projected reveal keeps its 20 px text.
D6: a shorter body, so the projected reveal keeps its size. Every figure and result stays."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text(encoding='utf-8'))
C = {c['id']: c for c in B['challenges']}
INFO = ('In the control condition, 23.5 per cent of participants preferred to sign their wives up for the job service rather than take a gift card payment. '
        'In the group that received the information, the sign-up rate went up to 32.0 per cent.')
D3 = C['dimant-proximity-estimate']['implication'].replace('such as a quiz answer', 'such as an answer to a baseball question')
D6E = ('Schultz and colleagues gave electricity feedback to 290 households in San Marcos, California. Light users shown only the neighbourhood average raised their daily use '
       'from 10.15 to 11.13 kWh over the longer term. With a smiley face added they stayed at baseline. Heavy users shown only the average used 21.29 kWh a day against 22.32 at baseline, a drop that was not statistically significant.')
D6I = ('The neighbourhood average pushed households that used less than average up towards it. A smiley face as a sign of approval kept them at their earlier level. '
       'If you compare people with others, add a sign of approval for those doing better than average, and pilot it first.')
D8I = ('In this lab game, a message on its own did not raise the share sent back, and a small fine with “most others comply” cut it with high stakes. '
       'Test a message before you pair it with a fine.')
SET = [
    ('dimant-deviant-choice', 'implication', D8I),
    ('biz05', 'explain', D6E),
    ('biz05', 'implication', D6I),
    ('misperceived-norms-support', 'follow.0.a', INFO),
    ('misperceived-norms-action', 'follow.0.a', INFO),
    ('dimant-proximity-estimate', 'implication', D3),
]
def put(c, path, val):
    o = c; parts = path.split('.')
    for p in parts[:-1]: o = o[int(p)] if isinstance(o, list) else o[p]
    k = parts[-1]; k = int(k) if isinstance(o, list) else k
    old = o.get(k) if isinstance(o, dict) else o[k]; o[k] = val; return old != val
n = sum(put(C[cid], path, val) for cid, path, val in SET)
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
