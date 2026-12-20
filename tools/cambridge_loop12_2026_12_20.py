"""Loop 12 council fixes to the Cambridge decisions (2026-12-20). Idempotent: each edit sets one field to its new text.
Only facts already in src/evidence.json are used.

D4: one phrase for the information group, from the stored quotes ("In the control condition, 23.5 percent ...", "the sign up rate goes up to 32.0 percent",
    "the information intervention"). The follow-up does not say what the information was beyond that.
D6: the reveal says what happened to heavy users shown only the average (evidence: baseline M = 22.32, longer-term M = 21.29, n.s.).
D7: the reveal title is a sentence. Table 2 counts "late-coming parents", averaged per period, so the unit is parents a week.
D8: the small fine alone (36.8%) is a high-stakes figure (Pun_NoInfo, high stakes), so one "With high stakes" opens the clause that holds both high-stakes figures.
D5: option 1 said "toward" (American); the options are pinned in tests/keyed_options.json.
M2: the 40 million is the platform's decisions, said in a few words."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text(encoding='utf-8'))
C = {c['id']: c for c in B['challenges']}
INFO = 'In the control condition 23.5 per cent chose to sign their wives up for the job service. In the group that received the information, the sign-up rate went up to 32.0 per cent.'
SET = [
    ('misperceived-norms-support', 'follow.0.q', 'What happened to the sign-ups for the job service?'),
    ('misperceived-norms-support', 'follow.0.a', INFO),
    ('misperceived-norms-action', 'follow.0.a', INFO),
    ('biz05', 'explain', 'Schultz and colleagues gave electricity feedback to 290 households in San Marcos, California. Light users shown only the neighbourhood average raised their daily use from 10.15 to 11.13 kWh over the longer term. Adding the smiley face kept them at baseline. Heavy users shown only the average used 21.29 kWh a day against 22.32 at baseline, a drop that was not statistically significant.'),
    ('bz08', 'answerTitle', 'At one of six fined centres, 7.25 parents a week were late before the fine, 12.5 under it and 15.25 after it ended'),
    ('bz08', 'chart.note', 'Late-coming parents per week at day-care centre 1, one of the six fined centres.'),
    ('dimant-deviant-choice', 'explain', 'Bicchieri, Dimant and Xiao find that, with 418 participants, the small fine plus “most think it’s right” raised the share sent back from 28.7% with neither to 42.7%, but only with low stakes. With high stakes, the fine plus “most others comply” cut it from 36.5% with neither to 22.2%, while the small fine alone gave 36.8%, no increase.'),
    ('dimant-polarizednorms-choice', 'options.0', 'Far more spread out, towards both ends'),
    ('mm-class-dilemma-ai-poll', 'explain', 'The message was scripted in advance and no AI model wrote it. It was accurate: it restates a finding from the 40 million decisions the platform collected.'),
]
def put(c, path, val):
    o = c; parts = path.split('.')
    for p in parts[:-1]: o = o[int(p)] if isinstance(o, list) else o[p]
    k = parts[-1]; k = int(k) if isinstance(o, list) else k
    old = o.get(k) if isinstance(o, dict) else o[k]; o[k] = val; return old != val
n = sum(put(C[cid], path, val) for cid, path, val in SET)
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
# the pinned option texts follow the deliberate change (tests/test_bank.py, invariant I11)
kp = ROOT / 'tests/keyed_options.json'; K = json.loads(kp.read_text(encoding='utf-8')); d5 = C['dimant-polarizednorms-choice']
K['dimant-polarizednorms-choice'] = {'keyed': [d5['options'][d5['answer']]], 'options': sorted(d5['options'])}
kp.write_text(json.dumps(K, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
