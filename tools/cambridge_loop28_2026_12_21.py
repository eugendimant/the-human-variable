"""Loop 28 (2026-12-21): shorter claim, scene and message, one word for the end of the fine. Idempotent."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]; bp = R / 'src/bank.json'
B = json.loads(bp.read_text(encoding='utf-8')); C = {c['id']: c for c in B['challenges']}
SET = {
    'civic-wallet-experts': {'forecast.claim': 'Fewer than a third of the economists predicted a rise in reporting.'},
    'misperceived-norms-support': {'scene': 'Researchers anonymously asked 500 men aged 18 to 35 in Riyadh whether women should be allowed to work outside the home.',
                                   'answerTitle': '87% of the men agreed. They guessed that 63% did'},
    'dimant-polarizednorms-choice': {'options': [x.replace('They stayed as close as after a tight norm', 'They chose the same as after a tight norm') for x in C['dimant-polarizednorms-choice']['options']], 'stage.caption': ''},
    'mm-class-dilemma-ai-poll': {'message': 'Across the world, sparing more lives over fewer was among the strongest preferences.'},
    'biz05': {'answerTitle': 'Light users raised their use when the card had no face'},
    'bz08': {'scene': 'Six day-care centres in Israel fined parents who came 10 or more minutes late. Late collections rose. Weeks later, the fine ended.',
             'forecast.claim': 'Once the fine ended, late collections fell back to their earlier level.',
             'stage.brief': 'Across the six fined centres, late collections settled at almost twice the earlier rate. Four centres without a fine did not change.'},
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
