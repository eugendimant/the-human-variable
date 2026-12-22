"""Loop 29 (2026-12-22): D3 asks for donations as an index, D5 option 4 is clearly false. Idempotent."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]; bp = R / 'src/bank.json'
B = json.loads(bp.read_text(encoding='utf-8')); C = {c['id']: c for c in B['challenges']}
SET = {
    'dimant-proximity-estimate': {'question': 'If donations were 100 in the group that saw no choices, what were they in the other group?'},
    'dimant-polarizednorms-choice': {'options': ['They gave very little' if 'larger' in x or 'almost nothing' in x else x for x in C['dimant-polarizednorms-choice']['options']]},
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
