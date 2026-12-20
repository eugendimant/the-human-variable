"""Loop 9 council fixes to the Cambridge decisions (2026-12-20). Idempotent: each edit sets one field to its new text.
Only facts already in src/evidence.json or the bank are used.

D4: the scene says the task in plain words before the slider asks (the men's own guess is a separate fact), and the slider caption names its unit.
D8: high and low stakes are defined once in the scene, the options use the two words, and the follow-up says high stakes
(evidence.json: "only when compliance is relatively cheap", "when compliance is more costly", "high stakes", "LS").
M2: the reveal fits the projector at full size, so its explanation drops the sentence the bars already carry.
Compliance here is sending back enough to avoid the fine, so the cost is the cost of returning more money, never the size of the fine."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text(encoding='utf-8'))
C = {c['id']: c for c in B['challenges']}
D4, D8, M2 = 'misperceived-norms-support', 'dimant-deviant-choice', 'mm-class-dilemma-ai-poll'
SET = [
    (M2, 'explain', 'The message was scripted in advance and no AI model wrote it. It was accurate: across 40 million decisions, the strongest preferences were for sparing humans over animals, sparing more lives and sparing young lives.'),
    (D4, 'scene', 'Researchers anonymously asked 500 men aged 18 to 35 in Riyadh whether women should be allowed to work outside the home. They also asked each man to guess what share of the other men in their session agreed. Your task is to estimate the share of the men who privately agreed.'),
    (D4, 'estimate.label', 'Per cent of the men who agreed'),
    (D8, 'scene', 'A second player chose how much money to send back to an investor. A small fine for sending back too little came alone or with a message about what most others do or what most think is right. High stakes: sending back enough to avoid the fine cost a lot. Low stakes: it cost little.'),
    (D8, 'options.0', 'Fine plus “most others comply”, high stakes'),
    (D8, 'options.2', 'Fine plus “most think it’s right”, low stakes'),
    (D8, 'answerTitle', 'Fine plus “most think it’s right”, only with low stakes'),
    (D8, 'explain', 'Bicchieri, Dimant and Xiao find that, with 418 University of Pennsylvania participants, the small fine plus “most think it’s right” raised the share sent back from 28.7% with neither to 42.7%, but only with low stakes. With high stakes, the fine plus “most others comply” cut the share sent back from 36.5% with neither to 22.2%.'),
    (D8, 'implication', 'In this lab game, a small fine with “most others comply” cut the share sent back with high stakes. With “most think it’s right”, it raised the share with low stakes. Test a message before you pair it with a fine.'),
    (D8, 'boundary', 'A lab money game with a small fine and messages about others, with low stakes and with high stakes.'),
    (D8, 'follow.0.q', 'Why did the high-stakes case backfire?'),
    (D8, 'chart.note', 'Share of money sent back, with low stakes.'),
]
def put(c, path, val):
    o = c; parts = path.split('.')
    for p in parts[:-1]: o = o[int(p)] if isinstance(o, list) else o[p]
    k = parts[-1]; k = int(k) if isinstance(o, list) else k
    old = o.get(k) if isinstance(o, dict) else o[k]; o[k] = val; return old != val
n = sum(put(C[cid], path, val) for cid, path, val in SET)
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
# the pinned option texts follow the deliberate change (tests/test_bank.py, invariant I11)
kp = ROOT / 'tests/keyed_options.json'; K = json.loads(kp.read_text(encoding='utf-8')); d8 = C[D8]
K[D8] = {'keyed': [d8['options'][d8['answer']]], 'options': sorted(d8['options'])}
kp.write_text(json.dumps(K, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
