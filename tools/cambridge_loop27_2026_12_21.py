"""Loop 27 (2026-12-21): the measure stands above the study's bars, shorter laptop texts. Idempotent."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]; bp = R / 'src/bank.json'
B = json.loads(bp.read_text(encoding='utf-8')); C = {c['id']: c for c in B['challenges']}
SET = {
    'civic-wallet-rank': {'stage.groups': [{'label': 'Share of lost wallets reported', 'rows': [['No money', 46], ['US$13.45 inside', 61], ['US$94.15 inside', 72]]}], 'stage.highlight': [0, 2], 'stage.caption': ''},
    'biz05': {'stage.groups': [{'label': 'Rise in light users’ daily use (kWh)', 'rows': [['Without a face', 0.98], ['With a smiley face', 0.1, '0.10']]}], 'stage.caption': '',
              'stage.brief': 'Heavy users did not raise their use, with or without the sad face.'},
    'bz08': {'stage.groups': [{'label': 'Late parents per week, one centre of six', 'rows': [['Before the fine', 7.25], ['While the fine applied', 12.5], ['After the fine ended', 15.25]]}], 'stage.highlight': [0, 2], 'stage.caption': ''},
    'dimant-deviant-choice': {'options.3': 'A message alone', 'stage.caption': 'One of the other options lowered it.'},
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
