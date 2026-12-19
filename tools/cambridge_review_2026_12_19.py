"""Round 2 review of the Cambridge sequence (council/round2_game.md): plain wording for executives. Re-runnable.

Run after tools/cambridge_british_2026_12_19.py. Each entry sets one field to its new text and prints before and after.
No option text, answer key, number or source changes: every number kept is in src/evidence.json (see the review).
- civic-wallet-experts: the claim states the measured 29% ("fewer than a third"), still true; the why-follow-up no longer guesses.
- dimant-proximity-estimate: the two comparisons named, "far more" not "ignored" (prox22 Table 2), no dashboards claim.
- misperceived-norms-support: "married" is not in the evidence quotes, so it goes; the earlier study is stated, not "many settings".
- dimant-polarizednorms-choice: shorter scene for the projector, implication from the abstract ("most individuals prefer extreme actions").
- biz05: the card and the smiley are introduced before the options name them.
- bz08: nurseries and late collections, the claim is "did not fall back" (abstract), nursery 1 numbers stated as such.
- dimant-deviant-choice: no game jargon (no trust game, trustee, weak penalty, returns), one name per message.
- dimant-deterrence-choice: shorter scene, no "card game" (not in the evidence)."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text())
C = {c['id']: c for c in B['challenges']}

SET = [
    ('civic-wallet-rank', 'boundary', 'Wallets handed to counter staff at banks, hotels, post offices, cultural venues and public offices in 355 cities across 40 countries.'),
    ('civic-wallet-experts', 'forecast.claim', 'Fewer than a third of the surveyed economists predicted that reporting would rise with more money.'),
    ('civic-wallet-experts', 'answerTitle', 'Fewer than a third of economists expected more money to raise reporting'),
    ('civic-wallet-experts', 'follow.2.a', 'The paper does not test why they missed it. It traces the rise itself to a combination of concern for the owner and an aversion to seeing oneself as a thief.'),
    ('dimant-proximity-estimate', 'scene', 'University of Pennsylvania students played repeated rounds of a charity game: give to, take from, or leave a donation. One group could see peers’ past choices and another could not.'),
    ('dimant-proximity-estimate', 'explain', 'Against a group that saw no one’s choices, donations fell by about 20%. In a separate comparison with their own earlier choices, people who saw peers took 21.9 points more from the charity (points were the game’s money). People copied bad examples far more than good ones.'),
    ('dimant-proximity-estimate', 'implication', 'If you publish how peers behave, expect bad examples to spread faster than good ones, and test whether a light shared-identity cue slows them, as it did here.'),
    ('dimant-proximity-estimate', 'boundary', 'Repeated giving game with University of Pennsylvania students. A third group also received a minimal shared-identity cue.'),
    ('dimant-proximity-estimate', 'study.n', '842 University of Pennsylvania students (Experiment 1)'),
    ('misperceived-norms-support', 'scene', 'Researchers anonymously asked 500 Saudi men aged 18 to 35 whether women should be allowed to work outside the home, and to guess how many peers agreed.'),
    ('misperceived-norms-support', 'boundary', '500 men aged 18 to 35 in Riyadh, in sessions of about 30. Beliefs concerned other men in the same session.'),
    ('misperceived-norms-support', 'study.n', '500 Saudi men'),
    ('misperceived-norms-support', 'follow.1.a', 'Yes. A well-known earlier study found that students believed they were more uncomfortable with campus drinking than the average student was.'),
    ('dimant-polarizednorms-choice', 'scene', 'A representative sample of US adults played a two-player contribution game, each choosing from 0 to 4. First they saw how others had chosen: close together, widely spread, or split between two extremes. Choosing 2 was the safe middle option.'),
    ('dimant-polarizednorms-choice', 'question', 'After seeing a split, two-camp pattern, how did people contribute?'),
    ('dimant-polarizednorms-choice', 'implication', 'Report the spread of team behaviour, not only the average. When others are split into two camps, most people pick an extreme rather than the middle.'),
    ('dimant-polarizednorms-choice', 'chart.note', 'Spread of contributions after seeing others’ choices.'),
    ('biz05', 'title', 'Feedback for low-use homes'),
    ('biz05', 'scene', 'Researchers hung cards on household doors showing the neighbourhood’s average electricity use. Some households were already efficient, using less than that average. For some of them, the card also carried a smiley face as a sign of approval.'),
    ('biz05', 'explain', 'Schultz and colleagues gave usage feedback to 290 households in San Marcos, California. Efficient homes shown only the neighbourhood average raised daily use from 10.15 to 11.13 kWh over the longer term. Adding the smiley face held them at baseline.'),
    ('biz05', 'boundary', 'Cards hung on the doors of 290 California homes, with electricity read from meters over about four weeks.'),
    ('bz08', 'title', 'Fines for late collection'),
    ('bz08', 'scene', 'In a field experiment, ten day nurseries in Israel tracked late collections for 20 weeks. In week 5, six nurseries began fining parents NIS 10 for arriving 10 or more minutes late. In week 17 the fine was dropped.'),
    ('bz08', 'forecast.claim', 'After the fine was removed, late collections did not fall back.'),
    ('bz08', 'answerTitle', 'Lateness roughly doubled and did not fall back'),
    ('bz08', 'explain', 'In Gneezy and Rustichini’s six fined nurseries, late collections settled at almost twice the earlier rate and stayed there after the fine ended. At nursery 1, one of the six, they rose from 7.25 a week before the fine to 15.25 after it ended. The four nurseries without a fine did not change.'),
    ('bz08', 'boundary', 'A small fine in ten nurseries over 20 weeks. The four control nurseries, with no fine, showed no change.'),
    ('bz08', 'follow.0.a', 'Yes. In the four nurseries without a fine, no noticeable change took place after the fourth week, or in any other week.'),
    ('bz08', 'study.n', '10 day nurseries, 20 weeks'),
    ('bz08', 'chart.note', 'Late collections per week at nursery 1, one of the six fined nurseries.'),
    ('dimant-deviant-choice', 'title', 'Small penalty, which message?'),
    ('dimant-deviant-choice', 'scene', 'In a lab game, one player received money and chose how much to send back to the sender. Researchers added a small penalty for sending back too little, alone or with a message about what most others do or what most think is right. Complying was cheap in some sessions and costly in others.'),
    ('dimant-deviant-choice', 'question', 'Which combination made people send more money back?'),
    ('dimant-deviant-choice', 'answerTitle', 'Penalty plus “most think it’s right”, only when complying is cheap'),
    ('dimant-deviant-choice', 'explain', 'With 418 University of Pennsylvania participants, Bicchieri, Dimant and Xiao show that the small penalty plus “most think it’s right” raised the share sent back to 42.7%, against 28.7% with neither, when complying was cheap. When complying was costly, the penalty plus “most others comply” cut the share sent back to 22.2%, against 36.5% with neither.'),
    ('dimant-deviant-choice', 'implication', 'Where complying is costly, do not pair a modest penalty with “most others comply”. Where it is cheap, pair the penalty with the reason the rule is right.'),
    ('dimant-deviant-choice', 'boundary', 'A lab money game with a small penalty and messages about others, at two levels of cost for complying.'),
    ('dimant-deviant-choice', 'follow.1.a', 'No. On its own, neither the small penalty nor either message made people send back more.'),
    ('dimant-deviant-choice', 'follow.2.a', 'Six: with or without the small penalty, each with no message, a message about what most others do, or a message about what most think is right.'),
    ('dimant-deviant-choice', 'study.design', 'Lab experiment'),
    ('dimant-deviant-choice', 'chart.labels.1', 'Small penalty + “most think it’s right”'),
    ('dimant-deviant-choice', 'chart.note', 'Share of money sent back, when complying was cheap.'),
    ('dimant-deterrence-choice', 'scene', 'In a lab game, 296 people could cheat for money. Cheaters were caught and fined with a set probability. The researchers varied how soon people learned the verdict, and how soon the fine followed.'),
    ('dimant-deterrence-choice', 'implication', 'Keep the verdict and the penalty on the same timetable. In this lab game, a quick verdict with a slow penalty was less effective.'),
]


def get(c, path):
    x = c
    for p in path.split('.'): x = x[int(p)] if p.isdigit() else x[p]
    return x


def put(c, path, v):
    *head, last = path.split('.'); x = c
    for p in head: x = x[int(p)] if p.isdigit() else x[p]
    x[int(last) if last.isdigit() else last] = v


changed = 0
for cid, path, new in SET:
    cur = get(C[cid], path)
    if cur != new:
        put(C[cid], path, new); changed += 1
        print(f'{cid} {path}\n  before: {cur}\n  after:  {new}')
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n')
print(changed, 'edits applied')
