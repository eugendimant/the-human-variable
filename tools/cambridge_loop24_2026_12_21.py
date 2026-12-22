"""Loop 24 (2026-12-21): laptops say only what the projector does not show, shorter D4 question and D3 label. Idempotent."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]; bp = R / 'src/bank.json'
B = json.loads(bp.read_text(encoding='utf-8')); C = {c['id']: c for c in B['challenges']}
SET = {   # stage.brief is what a laptop says after the reveal: only what the projector does not show, '' for nothing
    'civic-wallet-rank': {'stage.brief': 'Across all 40 countries together, money raised the share of wallets reported from 40% to 51%.'},
    'civic-wallet-experts': {'stage.brief': ''},
    'dimant-proximity-estimate': {'estimate.label': 'The other group’s donations',
                                  'stage.brief': 'The paper also finds that seeing peers take from the charity changed donations significantly more than seeing peers give.'},
    'misperceived-norms-support': {'question': 'What share of the men privately agreed?', 'stage.brief': '',
                                   'stage.question': 'What share of the men privately agreed that women should be allowed to work outside the home?'},
    'dimant-polarizednorms-choice': {'stage.brief': ''},
    'mm-class-dilemma-ai-poll': {'title': 'The brakes fail, with a message'},
    'bz08': {'stage.brief': 'In the six fined centres, late collections settled at almost twice the earlier rate and stayed there after the fine ended. Four centres without a fine did not change.'},
    'dimant-deviant-choice': {'stage.brief': ''},
}
n = 0
for cid, kv in SET.items():
    for path, val in kv.items():
        o = C[cid]; *ps, k = path.split('.')
        for p in ps: o = o[int(p)] if isinstance(o, list) else o[p]
        if o.get(k) != val: o[k] = val; n += 1
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
