"""Loop 23 (2026-12-21): study descriptions of D5, D6 and D8 checked against the papers, D2 names the missing share. Idempotent."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]; bp = R / 'src/bank.json'
B = json.loads(bp.read_text(encoding='utf-8')); C = {c['id']: c for c in B['challenges']}
SET = {
    'civic-wallet-experts': {'chart.note': 'Of the 279 economists, 22% predicted neither.'},
    'biz05': {'scene': 'Cards on household doors showed the home’s own electricity use and the neighbourhood average. Some cards also had a face: a smiley face for homes below the average (light users), a sad face for homes above it (heavy users).',
              'options': ['Without a face, light users used more', 'The sad face made heavy users use more than before', 'Without a face, heavy users used more', 'A smiley face kept light users at their earlier level'],
              'answerTitle': 'Without a smiley face, light users used more',
              'explain': 'Schultz and colleagues studied 290 households in San Marcos, California. Heavy users whose card had no face did not use more: 22.32 kWh a day before and 21.29 weeks later. Heavy users who also got the sad face cut their use from 20.62 to 19.39.',
              'stage.groups.0.label': 'Without a face', 'stage.groups.1.label': 'With a smiley face',
              'chart.labels': ['No face: before', 'No face: weeks later', 'Smiley face: before', 'Smiley face: weeks later']},
    'dimant-polarizednorms-choice': {'stage.caption': 'After two camps, most people chose a lot or very little.',
                                     'stage.groups.0.label': 'How far apart contributions were (variance)'},
    'mm-class-dilemma-ai-poll': {'answerTitle': 'Before and after the message'},
    'dimant-deviant-choice': {'scene': 'An investor sends money to a second player, who decides how much to send back. Sending back too little could bring a small fine, alone or with a message about what most others do or what most think is right. Complying, which means sending back enough, was cheap in some rounds and costly in others.'},
}
n = 0
for cid, kv in SET.items():
    for path, val in kv.items():
        o = C[cid]; *ps, k = path.split('.')
        for p in ps: o = o[int(p)] if isinstance(o, list) else o[p]
        if o.get(k) != val: o[k] = val; n += 1
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
