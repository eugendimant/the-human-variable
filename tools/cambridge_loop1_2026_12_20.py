"""Loop 1 council fixes to the Cambridge decisions (2026-12-20). Idempotent: each edit sets one field to its new text.

Wording only, from facts already in the bank and src/evidence.json. No key, option order, number or source changes except the
D6 option labels, which keep the same two true statements (0 and 3):
  D6 (biz05): one pair of labels, light users (below the neighbourhood average) and heavy users (above it).
  D5: polarised (British), no 'X, not Y', no claim beyond the 46% already in the reveal.
  D8: the reveal states what the study found. The authors' own attribution of the backfire is credited to them (abstract of deviant21).
  D1, D2: implications say what was measured.  D4: Riyadh, as in the source (bursztyn20: 500 Saudi males living across Riyadh)."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text(encoding='utf-8'))
C = {c['id']: c for c in B['challenges']}

SET = [
    # D1
    ('civic-wallet-rank', 'implication', 'When designing controls, make the owner and what is at stake visible. Wallets that held more money were reported to the owner more often.'),
    # D2
    ('civic-wallet-experts', 'implication', 'Most economists did not foresee the rise, although they were less miscalibrated than laypeople. Test honesty controls on a small scale before you scale them.'),
    # D4
    ('misperceived-norms-support', 'scene', 'Researchers anonymously asked 500 men aged 18 to 35 in Riyadh whether women should be allowed to work outside the home. They also asked them to estimate what share of their peers agreed.'),
    ('misperceived-norms-support', 'study.n', '500 men in Riyadh'),
    # D5
    ('dimant-polarizednorms-choice', 'concept', 'Polarised norms'),
    ('dimant-polarizednorms-choice', 'explain', 'With 1,203 US adults, Dimant and colleagues find that a polarised norm, with others split into two camps, produced far more spread-out contributions than a tight norm. The spread, measured as variance, was 2.68 against 1.26. People contributed either a lot or very little. When most others gave zero and the rest gave the maximum of four, 46% still contributed more than the safe middle option of two.'),
    ('dimant-polarizednorms-choice', 'implication', 'Report the full spread of team behaviour as well as the average. When others split into two camps, contributions spread out towards both ends.'),
    ('dimant-polarizednorms-choice', 'follow.0.q', 'What do tight, loose and polarised mean?'),
    ('dimant-polarizednorms-choice', 'follow.0.a', 'Tight means others’ choices sat close together, loose means they were widely spread, and polarised means they sat in two camps at the extremes.'),
    ('dimant-polarizednorms-choice', 'follow.1.a', 'In loose and polarised environments, personal traits and values played a larger role in what people actually did.'),
    # D6: light users and heavy users, nothing else
    ('biz05', 'title', 'Feedback for light and heavy users'),
    ('biz05', 'scene', 'Researchers hung a card on household doors showing the neighbourhood’s average electricity use. Households below that average are light users here, and households above it are heavy users. For some light users, the card also carried a smiley face as a sign of approval.'),
    ('biz05', 'options', ['Some light users raised their use', 'The smiley made heavy users use more', 'Heavy users raised their use', 'A smiley face kept light users at their earlier level']),
    ('biz05', 'explain', 'Schultz and colleagues gave electricity feedback to 290 households in San Marcos, California. Light users shown only the neighbourhood average raised their daily use from 10.15 to 11.13 kWh over the longer term. Adding the smiley face kept them at baseline.'),
    ('biz05', 'implication', 'Any comparison with others should come with explicit approval if you want to praise light users who already do better than average. It is also worth piloting whether those below the norm drift upwards.'),
    ('biz05', 'follow.1.a', 'Among light users measured in the first week, those that saw only the neighbourhood average rose from 10.38 to 11.27 kWh per day, and they stayed higher three weeks later.'),
    ('biz05', 'follow.2.q', 'Did heavy users keep saving?'),
    ('biz05', 'follow.2.a', 'Heavy users given only the average cut 1.22 kWh per day in the first week. Over the longer term their use was 21.29 kWh per day against a 22.32 baseline, a drop that was not statistically significant.'),
    ('biz05', 'chart.note', 'Daily electricity use of light users, kWh.'),
    # D8: what the study found, and whose reading of the backfire it is
    ('dimant-deviant-choice', 'implication', 'In this lab game, a small penalty with “most others comply” cut the share sent back when complying was costly. With “most think it’s right”, it raised the share when complying was cheap. Test a message before you pair it with a penalty.'),
    ('dimant-deviant-choice', 'follow.0.q', 'Why did the costly case backfire?'),
    ('dimant-deviant-choice', 'follow.0.a', 'The authors’ additional experiments attribute it to the penalty being seen as unjustified, at least by some people.'),
]

def put(c, path, val):
    parts = path.split('.'); o = c
    for p in parts[:-1]: o = o[int(p)] if isinstance(o, list) else o[p]
    k = parts[-1]; k = int(k) if isinstance(o, list) else k
    old = o[k]; o[k] = val; return old != val

n = sum(put(C[cid], path, val) for cid, path, val in SET)
for t in B['themes']:   # the norms principle, in British spelling
    if t['id'] == 'norms' and 'polarized' in t['principle']: t['principle'] = t['principle'].replace('polarized', 'polarised'); n += 1
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print(n, 'fields changed')
