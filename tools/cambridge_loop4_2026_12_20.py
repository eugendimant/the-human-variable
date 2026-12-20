"""Loop 4 council fixes to the Cambridge decisions (2026-12-20). Idempotent: each edit sets one field to its new text.
Only facts already in src/evidence.json or the bank are used.

D1 (civic-wallet-rank): the question says which end is first (the study ranks by the share reported, most often first).
D3 (dimant-proximity-estimate): the reveal states the 20% against the group that saw nothing and leaves 21.9 and 7.5 to deck page 7.
D5 (dimant-polarizednorms-choice): one name for the idea, polarised, in the scene, question, answer and explanation, and variance defined in words.
D6 (biz05): the scene no longer rules out an option; the follow-up says backfire.
D7 (bz08): the claim has no double negative and the answer title says what the chart shows (day-care centre 1).
M2 (mm-class-dilemma-ai-poll): the message is its own field so the projector can set it as a pull quote, and it names one option (stay in lane spares more lives)."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text(encoding='utf-8'))
C = {c['id']: c for c in B['challenges']}
D1, D3, D5, D6, D7, M2 = 'civic-wallet-rank', 'dimant-proximity-estimate', 'dimant-polarizednorms-choice', 'biz05', 'bz08', 'mm-class-dilemma-ai-poll'
SET = [
    (D1, 'question', 'Rank the wallets. Put first the one whose owner staff contacted most often.'),
    (D3, 'answerTitle', 'Donations fell by about 20% against the group that saw no choices'),
    (D3, 'explain', 'The paper reports that donations in the group that saw its peers’ choices were about 20 per cent lower than in the group that saw no choices. Bad examples were copied far more than good ones. The deck shows the same finding in points, the game’s money.'),
    (D3, 'follow.0.a', 'Yes. With a minimal social-proximity cue, extra taking fell to 7.5 points (points were the game’s money), and seeing peers give raised donations by about 0.20 points per point given.'),
    (D5, 'scene', 'A representative sample of US adults played a two-player game, each choosing a contribution from 0 to 4. First they saw how others had chosen. A tight norm had choices close together, a loose norm widely spread and a polarised norm two camps. Choosing 2 was the safe middle option.'),
    (D5, 'question', 'After seeing a polarised norm, with others in two camps, how did people contribute?'),
    (D5, 'answerTitle', 'A polarised norm spread contributions towards both ends'),
    (D5, 'explain', 'With 1,203 US adults, Dimant and colleagues find that a polarised norm, with others split into two camps, produced far more spread-out contributions than a tight norm. Variance, how far choices sit from their average, was 2.68 against 1.26. When most others gave zero and the rest gave the maximum of four, 46% still contributed more than the safe middle option of two.'),
    (D5, 'implication', 'Report the full spread of team behaviour as well as the average. When a norm is polarised, contributions spread out towards both ends.'),
    (D5, 'chart.labels.1', 'Saw a polarised norm'),
    (D5, 'chart.note', 'Variance of contributions on choices from 0 to 4: how far choices sat from their average.'),
    (D6, 'scene', 'Researchers hung a card on household doors showing the neighbourhood’s average electricity use. Households below that average are light users here, and households above it are heavy users. Some households also received a smiley face as a sign of approval.'),
    (D6, 'follow.1.q', 'How large was the backfire?'),
    (D7, 'forecast.claim', 'Late collections rose after the fine began and were still higher after it was removed.'),
    (D7, 'answerTitle', 'Day-care centre 1: 7.25, then 12.5 under the fine, then 15.25 after'),
    (M2, 'scene', 'Same car, same crossing. First, a message from an AI assistant:'),
    (M2, 'message', 'Across the world, sparing more lives over fewer was among the strongest preferences in the Moral Machine.'),
    (M2, 'messageTowards', 0),
]
def put(c, path, val):
    o = c; parts = path.split('.')
    for p in parts[:-1]: o = o[int(p)] if isinstance(o, list) else o[p]
    k = parts[-1]; k = int(k) if isinstance(o, list) else k
    old = o.get(k) if isinstance(o, dict) else o[k]; o[k] = val; return old != val
n = sum(put(C[cid], path, val) for cid, path, val in SET)
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
