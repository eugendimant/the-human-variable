"""Loop 26 (2026-12-21): options that answer the question, plain system lines, D5 has a name. Idempotent."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]; bp = R / 'src/bank.json'
B = json.loads(bp.read_text(encoding='utf-8')); C = {c['id']: c for c in B['challenges']}
SET = {
    'dimant-proximity-estimate': {'estimate.label': 'Donations after seeing peers’ choices'},
    'dimant-polarizednorms-choice': {'title': 'Seeing two camps',
        'options': ['They spread out towards both ends', 'They gathered in the middle, around 2', 'They stayed as close as after a tight norm', 'They followed the larger of the two camps'],
        'stage.caption': 'Most people who saw two camps chose the extremes.'},
    'biz05': {'options': ['Without a face, light users raised their use', 'A sad face made heavy users raise their use', 'Without a face, heavy users raised their use', 'A smiley face held light users steady'],
              'answerTitle': 'Without a smiley face, light users raised their use',
              'explain': 'Schultz and colleagues studied 290 households in San Marcos, California. Heavy users whose card had no face did not raise their use: 22.32 kWh a day before and 21.29 weeks later. Heavy users who also got the sad face cut their use from 20.62 to 19.39.',
              'stage.brief': 'Heavy users whose card had no face did not raise their use: 22.32 kWh a day before and 21.29 weeks later. Heavy users who also got the sad face cut their use from 20.62 to 19.39.'},
    'mm-class-dilemma-ai-poll': {'stage.brief': 'The message was scripted in advance and no AI model wrote it. Its claim is accurate.',
                                 'implication': 'When an AI reports what most people prefer, it states a norm. Test what such a message does to a choice before you deploy it.',
                                 'stage.takeaway': 'When an AI reports what most people prefer, it states a norm.'},
    'dimant-deviant-choice': {'scene': 'An investor sends money to a second player, who decides how much to send back. There was a small fine for sending back too little, a message about others, both or neither. Sending back enough, called complying, was cheap in some rounds and costly in others.'},
}
n = 0
for cid, kv in SET.items():
    for path, val in kv.items():
        o = C[cid]; *ps, k = path.split('.')
        for p in ps: o = o[int(p)] if isinstance(o, list) else o[p]
        if o.get(k) != val: o[k] = val; n += 1
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
