"""Loop 30 (2026-12-22): natural wording for the D3 takeaway, D7 laptop text and D8 scene. Idempotent."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]; bp = R / 'src/bank.json'
B = json.loads(bp.read_text(encoding='utf-8')); C = {c['id']: c for c in B['challenges']}
SET = {
    'civic-wallet-rank': {'question': 'Rank the wallets from most to least often reported to the owner.'},
    'dimant-proximity-estimate': {'stage.takeaway': 'Showing what peers do can make people less generous.',
        'implication': C['dimant-proximity-estimate']['implication'].replace('can lower good behaviour, so test it first', 'can make people less generous, so test it first')},
    'bz08': {'stage.brief': 'Across the six fined centres, late collections settled at almost twice the earlier rate. Four centres without a fine saw no noticeable change.'},
    'dimant-deviant-choice': {'scene': C['dimant-deviant-choice']['scene'].replace('An investor sends money to a second player, who decides how much to send back.', 'An investor sent money to a second player, who decided how much to send back.')},
}
n = 0
for cid, kv in SET.items():
    for path, val in kv.items():
        o = C[cid]; *ps, k = path.split('.')
        for p in ps: o = o[int(p)] if isinstance(o, list) else o[p]
        k = int(k) if isinstance(o, list) else k
        if (o[k] if isinstance(o, list) else o.get(k)) != val: o[k] = val; n += 1
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
