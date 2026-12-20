"""Loop 5 council fixes to the Cambridge decisions (2026-12-20). Idempotent: each edit sets one field to its new text.
Only facts already in src/evidence.json or the bank are used.

D1: the verb is "reported", the one the reveal uses. D3: no pointer to a deck the room never holds; the slider names the control group.
D4: the title no longer reads as if the 87% had guessed 63; the men's own guess (63, evidence.json "63 percent ... of other session participants agree") is stored
as estimate.also so the projector can draw it on the strip. D5: options 3 and 4 stop reading as the same answer. D8: plain verb, and who the money goes back to
(evidence.json: the investor and the trustee). Preset: the waiting blurb names no later decision."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text(encoding='utf-8'))
C = {c['id']: c for c in B['challenges']}
SET = [
    ('civic-wallet-rank', 'question', 'Rank the wallets. Put first the one most often reported to its owner by the staff who found it.'),
    ('dimant-proximity-estimate', 'explain', 'The paper reports that donations in the group that saw its peers’ choices were about 20 per cent lower than in the group that saw no choices. Bad examples were copied far more than good ones.'),
    ('dimant-proximity-estimate', 'estimate.label', 'Drop in donations vs the group that saw no choices'),
    ('misperceived-norms-support', 'answerTitle', '87% of the men agreed. The men’s average guess was 63%'),
    ('misperceived-norms-support', 'estimate.also', {'value': 63, 'label': 'The men’s own guess, 63%'}),
    ('dimant-polarizednorms-choice', 'options.2', 'Spread out about as much as after a tight norm'),
    ('dimant-polarizednorms-choice', 'options.3', 'Followed the larger of the two camps'),
    ('dimant-deviant-choice', 'scene', 'In a lab game, an investor sent money to a second player, who chose how much to send back. A small fine for sending back too little came alone or with a message about what most others do or what most think is right. Avoiding it cost little in some sessions, a lot in others.'),
    ('dimant-deviant-choice', 'question', 'Which of these made people send more money back?'),
]
def put(c, path, val):
    o = c; parts = path.split('.')
    for p in parts[:-1]: o = o[int(p)] if isinstance(o, list) else o[p]
    k = parts[-1]; k = int(k) if isinstance(o, list) else k
    old = o.get(k) if isinstance(o, dict) else o[k]; o[k] = val; return old != val
n = sum(put(C[cid], path, val) for cid, path, val in SET)
for p in B['presets']:
    if p['id'] == 'cambridge-emba-2027':
        new = 'Lost wallets, peers’ choices and group norms: what rules, messages and incentives do to what people do.'
        n += p['blurb'] != new; p['blurb'] = new
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
