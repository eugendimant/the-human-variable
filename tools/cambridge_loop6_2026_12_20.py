"""Loop 6 council fixes to the Cambridge decisions (2026-12-20). Idempotent: each edit sets one field to its new text.
Only numbers already in src/evidence.json are used.

D5: the projected reveal reads without the word variance or a second statistic nobody has met (evidence.json: sigma squared 2.68 against 1.26, and 46%).
D8: the question names its comparison, the game with neither the fine nor a message (evidence.json: 28.7% baseline, 42.7% and 22.2%).
D6: the decision title carries the electricity subject, so the deck and the game use one name."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text(encoding='utf-8'))
C = {c['id']: c for c in B['challenges']}
SET = [
    ('dimant-polarizednorms-choice', 'explain', 'With 1,203 US adults, Dimant and colleagues find that after seeing others split into two camps, people’s choices differed from one another more than twice as much as after seeing a tight norm. The usual measure of that spread, the variance, was 2.68 against 1.26. When most others gave 0 and the rest gave 4, 46% still gave more than the safe middle option of 2.'),
    ('dimant-deviant-choice', 'question', 'Compared with a game with no fine and no message, which of these made people send more money back?'),
    ('biz05', 'title', 'Energy bills: feedback for light and heavy users'),
]
def put(c, path, val):
    o = c; parts = path.split('.')
    for p in parts[:-1]: o = o[int(p)] if isinstance(o, list) else o[p]
    k = parts[-1]; k = int(k) if isinstance(o, list) else k
    old = o.get(k) if isinstance(o, dict) else o[k]; o[k] = val; return old != val
n = sum(put(C[cid], path, val) for cid, path, val in SET)
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
