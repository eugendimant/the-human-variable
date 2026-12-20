"""Loop 3 council fixes to the Cambridge decisions (2026-12-20). Idempotent: each edit sets one field to its new text.
Only facts already in src/evidence.json or the bank are used.

D3 (dimant-proximity-estimate): the title and the explanation say what the paper reports, a drop of about 20% against the group that saw nothing,
and keep the 21.9 and 7.5 points as a separate comparison with the person's own earlier choices.
D7 (bz08): one word, day-care centre, as in the study and the deck; six of ten fined; NIS explained.
D8 (dimant-deviant-choice): fine, as in the deck, and what complying means in plain words.
D6 (biz05) and D2 (civic-wallet-experts): plain words for a manager."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text(encoding='utf-8'))
C = {c['id']: c for c in B['challenges']}
D7, D8, D3 = 'bz08', 'dimant-deviant-choice', 'dimant-proximity-estimate'
SET = [
    (D3, 'answerTitle', 'Donations fell by about 20% against the group that saw nothing'),
    (D3, 'explain', 'The paper reports that donations in the group that saw its peers’ choices fell by about 20% compared with the group that saw no one’s choices. A separate comparison uses each person’s own earlier choices: people who saw peers took on average an additional 21.9 points from the charity, against 7.5 with a social-proximity cue (points were the game’s money). Bad examples were copied far more than good ones.'),
    (D3, 'follow.0.q', 'Did a social-proximity cue help?'),
    (D3, 'boundary', 'Repeated giving game with University of Pennsylvania students. A third group also received a social-proximity cue: each member’s answer to a baseball question, shown with the group’s choices.'),
    (D7, 'scene', 'Ten day-care centres in Israel recorded late collections for 20 weeks. From week 5, parents at six of the centres paid a fine of NIS 10 (new Israeli shekels) per child if they arrived 10 or more minutes late. The fine was dropped in week 17.'),
    (D7, 'explain', 'In Gneezy and Rustichini’s six fined day-care centres, late collections settled at almost twice the earlier rate and stayed there after the fine ended. At day-care centre 1, one of the six, they rose from 7.25 a week before the fine to 15.25 after it ended. The four day-care centres without a fine did not change.'),
    (D7, 'boundary', 'Ten day-care centres over 20 weeks, six of them fined. The four control centres, with no fine, showed no change.'),
    (D7, 'follow.0.a', 'Yes. In the four day-care centres without a fine, no noticeable change took place after the fourth week, or in any other week.'),
    (D7, 'follow.1.a', 'NIS 10 (new Israeli shekels) per child for parents arriving 10 or more minutes late.'),
    (D7, 'study.n', '10 day-care centres, 20 weeks'),
    (D7, 'chart.note', 'Late collections per week at day-care centre 1, one of the six fined centres.'),
    (D8, 'title', 'Small fine, which message?'),
    (D8, 'scene', 'In a lab game, one player was given money and decided how much to send back. Researchers added a small fine for sending back too little, alone or with a message about what most others do or what most think is right. Avoiding the fine cost little in some sessions and a lot in others.'),
    (D8, 'options.0', 'Fine plus “most others comply”, when avoiding the fine cost a lot'),
    (D8, 'options.1', 'Small fine alone'),
    (D8, 'options.2', 'Fine plus “most think it’s right”, when avoiding the fine cost little'),
    (D8, 'answerTitle', 'Fine plus “most think it’s right”, only when avoiding it cost little'),
    (D8, 'explain', 'Bicchieri, Dimant and Xiao find that, with 418 University of Pennsylvania participants, the small fine plus “most think it’s right” raised the share sent back from 28.7% with neither to 42.7%, but only when avoiding the fine cost little. When it cost a lot, the fine plus “most others comply” cut the share sent back from 36.5% with neither to 22.2%.'),
    (D8, 'implication', 'In this lab game, a small fine with “most others comply” cut the share sent back when avoiding the fine cost a lot. With “most think it’s right”, it raised the share when avoiding the fine cost little. Test a message before you pair it with a fine.'),
    (D8, 'boundary', 'A lab money game with a small fine and messages about others, at two levels of cost for sending back enough to avoid the fine.'),
    (D8, 'follow.0.q', 'Why did the costly case backfire?'),
    (D8, 'follow.0.a', 'The authors’ additional experiments attribute it to the fine being seen as unjustified, at least by some people.'),
    (D8, 'follow.1.q', 'Did the fine work on its own?'),
    (D8, 'follow.1.a', 'No. On its own, neither the small fine nor either message made people send back more.'),
    (D8, 'follow.2.a', 'Six: with or without the small fine, each with no message, a message about what most others do, or a message about what most think is right.'),
    (D8, 'chart.labels.0', 'No fine, no message'),
    (D8, 'chart.labels.1', 'Small fine + “most think it’s right”'),
    (D8, 'chart.note', 'Share of money sent back, when avoiding the fine cost little.'),
    ('biz05', 'implication', 'Showing the neighbourhood average pushed households that used less than average up towards it. A smiley face as a sign of approval kept them at their earlier level. If you compare people with others, add a sign of approval for those already doing better than average, and pilot it first.'),
    ('civic-wallet-experts', 'implication', 'Most economists did not foresee the rise, although they were closer to the result than laypeople. Test honesty controls on a small scale before you scale them.'),
]
def put(c, path, val):
    o = c; parts = path.split('.')
    for p in parts[:-1]: o = o[int(p)] if isinstance(o, list) else o[p]
    k = parts[-1]; k = int(k) if isinstance(o, list) else k
    old = o[k]; o[k] = val; return old != val
n = sum(put(C[cid], path, val) for cid, path, val in SET)
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
kp = ROOT / 'tests/keyed_options.json'; K = json.loads(kp.read_text(encoding='utf-8')); c = C[D8]
K[D8] = {'keyed': sorted([c['options'][c['answer']]]), 'options': sorted(c['options'])}
kp.write_text(json.dumps(K, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
