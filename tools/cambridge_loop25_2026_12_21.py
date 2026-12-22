"""Loop 25 (2026-12-21): D8 describes all six conditions, D6 shows the rise as two bars. Idempotent."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]; bp = R / 'src/bank.json'
B = json.loads(bp.read_text(encoding='utf-8')); C = {c['id']: c for c in B['challenges']}
SET = {
    'dimant-proximity-estimate': {'stage.brief': 'Seeing peers take from the charity changed donations more than seeing peers give.'},
    # the panel shows the rise itself: 11.13 - 10.15 and 10.14 - 10.04 kWh, both in the chart
    'biz05': {'stage.groups': [{'rows': [['Without a face', 0.98], ['With a smiley face', 0.1, '0.10']]}], 'stage.highlight': [0, 0],
              'stage.caption': 'Rise in light users’ daily electricity use, kWh.',
              'stage.brief': 'Heavy users whose card had no face did not use more: 22.32 kWh a day before and 21.29 weeks later. Heavy users who also got the sad face cut their use from 20.62 to 19.39.'},
    'mm-class-dilemma-ai-poll': {'implication': 'An AI that reports what most people prefer tells people what is normal. Test what such a message does to a choice before you deploy it.',
                                 'stage.takeaway': 'An AI that reports what most people prefer tells people what is normal.'},
    'dimant-deviant-choice': {
        'scene': 'An investor sends money to a second player, who decides how much to send back. Some players faced a small fine for sending back too little, some saw a message about others, some had both and some neither. Sending back enough, called complying, was cheap in some rounds and costly in others.',
        'question': 'Which of these clearly raised the share sent back?',
        'answerTitle': 'A fine plus “most think it’s right” helped, but only when complying was cheap',
        'stage.groups.0.label': 'Share sent back when complying was cheap', 'stage.caption': 'No other option clearly raised it.'},
}
n = 0
for cid, kv in SET.items():
    for path, val in kv.items():
        o = C[cid]; *ps, k = path.split('.')
        for p in ps: o = o[int(p)] if isinstance(o, list) else o[p]
        if o.get(k) != val: o[k] = val; n += 1
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
