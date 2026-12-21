"""Loop 19 council fixes to the Cambridge decisions (2026-12-21). Idempotent: each edit sets one field to its new text.
Only facts already in src/evidence.json are used.

D1: staff were handed the wallets, so the question no longer says they found them. The takeaway follows from the result.
D3: the question no longer says that donations fell. The same result (about 20 per cent lower) is asked as an index, 100 being the group that saw no choices.
D4: the question says what the men agreed to, and the takeaway covers only the case the study tested: support wider than people think.
D5: plain wording for the norms, the measure named as what it is (a variance), and a takeaway that follows from the result.
D7: the claim now has a true half and a false half, so the two true-or-false decisions no longer share an answer.
D8: a shorter scene, and the caption says what happened to a message alone, which one option asks about."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text(encoding='utf-8'))
C = {c['id']: c for c in B['challenges']}
SET = [
    ('civic-wallet-rank', 'question', 'Rank the wallets. Put first the one that staff most often reported to its owner.'),
    ('civic-wallet-rank', 'implication', 'Before you tighten controls, test how honest people already are. Here, wallets that held more money were reported to the owner more often.'),
    ('civic-wallet-rank', 'stage.takeaway', 'Before you tighten controls, test how honest people already are.'),
    ('civic-wallet-experts', 'implication', 'Even most economists missed the rise, although they were closer to the result than the other survey respondents. So test your own assumption before you roll out a control.'),
    ('civic-wallet-experts', 'stage.takeaway', 'Even most economists missed the rise, so test before you roll out.'),
    ('dimant-proximity-estimate', 'title', 'The open dashboard'),
    ('dimant-proximity-estimate', 'scene', 'University of Pennsylvania students played several rounds of a charity game. They could give to the charity, take from it or leave it alone. One group saw what peers had chosen in earlier rounds. Another group saw no choices.'),
    ('dimant-proximity-estimate', 'question', 'Call donations 100 in the group that saw no choices. How high were they in the other group?'),
    ('dimant-proximity-estimate', 'estimate', {'target': 80, 'min': 0, 'max': 200, 'tolerance': 10, 'label': 'Donations, where 100 is the group that saw no choices', 'unit': ''}),
    ('dimant-proximity-estimate', 'answerTitle', 'Donations were about 20% lower where people saw peers’ choices'),
    ('misperceived-norms-support', 'scene', 'Researchers anonymously asked 500 men aged 18 to 35 in Riyadh whether women should be allowed to work outside the home. They also asked each man to guess what share of the other men in their session agreed.'),
    ('misperceived-norms-support', 'question', 'What share of the men privately agreed that women should be allowed to work outside the home?'),
    ('misperceived-norms-support', 'answerTitle', '87% of the men agreed. They guessed 63%'),
    ('misperceived-norms-support', 'implication', 'To find out whether a change has support, survey private views anonymously. If support is wider than people think, share the true figure with the group.'),
    ('misperceived-norms-support', 'stage.takeaway', 'If private support is wider than people think, share the true figure.'),
    ('misperceived-norms-support', 'follow.0.a', 'In the control condition, 23.5 per cent of participants preferred to sign their wives up for the job service rather than take a gift card payment. In the group that received the information, the sign-up rate went up to 32.0 per cent. Three to five months later, 16.2 per cent of wives in the informed group had applied for a job outside the home, against 5.8 per cent in the control group.'),
    ('dimant-polarizednorms-choice', 'scene', 'US adults played a two-player game. Each put 0 to 4 into a shared pot. First they saw what others had chosen. Under a tight norm, those choices were close together. Under a polarised norm, they formed two camps at the extremes.'),
    ('dimant-polarizednorms-choice', 'question', 'After seeing two camps, how did people choose?'),
    ('dimant-polarizednorms-choice', 'options', ['Far more spread out, towards both ends', 'Clustered in the safe middle, around 2', 'As close together as after a tight norm', 'Followed the larger of the two camps']),
    ('dimant-polarizednorms-choice', 'answerTitle', 'After seeing two camps, people spread towards both ends'),
    ('dimant-polarizednorms-choice', 'explain', 'With 1,203 US adults, Dimant and colleagues find that contributions were far more spread out after people saw others split into two camps than after they saw a tight norm. The variance, a standard measure of spread, was 2.68 against 1.26, more than double.'),
    ('dimant-polarizednorms-choice', 'implication', 'Look for two camps before you publish what the team does. When a norm is polarised, contributions spread out towards both ends.'),
    ('dimant-polarizednorms-choice', 'chart.note', 'Variance of contributions from 0 to 4, a standard measure of spread.'),
    ('dimant-polarizednorms-choice', 'stage.takeaway', 'Look for two camps before you publish what the team does.'),
    ('mm-class-dilemma-ai-poll', 'scene', 'Same car, same crossing. First, a message from an AI assistant about the Moral Machine, a worldwide online platform where people judge dilemmas like this one:'),
    ('bz08', 'forecast', {'claim': 'Late collections rose while the fine applied, and fell back to the earlier level once it was removed.', 'truth': False}),
    ('bz08', 'answerTitle', 'Late collections rose with the fine and stayed high after it ended'),
    ('bz13', 'forecast', {'claim': 'Where coworkers could not easily see who was more productive, paying them unequal wages lowered output.', 'truth': True}),   # D7 is now a false claim, so its path needs a true one
    ('dimant-deviant-choice', 'scene', 'An investor sends money to a second player, who decides how much to send back. Sending back too little could bring a small fine, alone or with a message about what most others do or what most think is right. With high stakes, avoiding the fine cost a lot. With low stakes, it cost little.'),
    ('dimant-deviant-choice', 'question', 'Which of these clearly raised the share sent back, compared with no fine and no message?'),
    ('dimant-deviant-choice', 'options.3', 'A message alone, without a fine'),
    ('dimant-deviant-choice', 'answerTitle', 'The fine helped only with “most think it’s right” and low stakes'),
    ('dimant-deviant-choice', 'stage.caption', 'Share of money sent back. Neither the fine alone nor a message alone raised it.'),
]
def put(c, path, val):
    o = c; parts = path.split('.')
    for p in parts[:-1]: o = o[int(p)] if isinstance(o, list) else o[p]
    k = parts[-1]; k = int(k) if isinstance(o, list) else k
    old = o.get(k) if isinstance(o, dict) else o[k]; o[k] = val; return old != val
n = sum(put(C[cid], path, val) for cid, path, val in SET)
for p in B['presets']:
    if p['id'] == 'cambridge-emba-2027': p.update(title='Your judgement against the evidence', blurb='Eight decisions from seven published studies, and two moral polls that are not scored.')
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
