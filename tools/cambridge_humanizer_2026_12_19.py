"""Eugen's humanizer wording for the nine decisions of the Cambridge sequence (2026-12-19). Re-runnable.

Run after tools/cambridge_wording_2026_12_19.py, tools/cambridge_british_2026_12_19.py and tools/cambridge_review_2026_12_19.py.
Only scene, answerTitle, explain and implication change, as merged with the facts and house style by the coordinator
(session4_thv/humanizer/field_edits.json, copied here so the bank can be rebuilt from the repository alone).
Three minimal changes to the table keep the house limits: D1 answerTitle and D8 scene shortened to the word caps (tests/test_bank.py::test_short_copy),
D3 answerTitle keeps the 20% the estimate is scored on, and D9 scene keeps "lab game" (its implication says "this lab game",
and the tutor answers "What is the game?" from it). No number, option, answer key, truth value, source, title, question, follow-up or boundary changes."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text())
C = {c['id']: c for c in B['challenges']}

EDITS = json.loads(r'''
{
 "civic-wallet-rank": {
  "scene": "Researchers gave ‘lost’ wallets to staff at banks, hotels, post offices and police stations. In the US, UK and Poland, the wallets held no money, US$13.45 or US$94.15.",
  "answerTitle": "The more cash in a wallet, the more often it was reported",
  "explain": "The share of wallets reported to the owner rose from 46% with no money to 61% with US$13.45 and 72% with US$94.15. Across the 40 countries studied, money in the wallet raised reporting from 40% to 51%.",
  "implication": "When designing controls, make the owner and what is at stake visible. People are less willing to take more when it would clearly feel like theft."
 },
 "civic-wallet-experts": {
  "scene": "279 academic economists and 299 other survey respondents were asked how adding cash to a lost wallet would change how often US wallets are reported to the owner.",
  "answerTitle": "Fewer than a third of economists thought more money would raise reporting",
  "explain": "Of the 279 economists, 49% predicted a decrease and 29% an increase. Of the 299 laypeople, just 18% predicted an increase.",
  "implication": "Pilot honesty controls on a small scale before scaling them. Most economists did not foresee the rise, although they were less miscalibrated than laypeople."
 },
 "dimant-proximity-estimate": {
  "scene": "University of Pennsylvania students played several rounds of a charity game. They could give to the charity, take from it or leave it alone. Some could see what peers had chosen in earlier rounds and others could not.",
  "answerTitle": "Seeing what others did cut donations by about 20%",
  "explain": "Compared with a group that could see no one’s choices, donations fell by about 20%. In a separate comparison with their own earlier choices, people who saw peers took 21.9 points more from the charity (points were the game’s money). Bad examples were copied far more than good ones.",
  "implication": "If you publish how peers behave, bad examples are likely to spread faster than good ones. Test whether a light shared-identity cue slows the spread, as it did here."
 },
 "misperceived-norms-support": {
  "scene": "Researchers anonymously asked 500 men aged 18 to 35 in Saudi Arabia whether women should be allowed to work outside the home. They also asked them to estimate what share of their peers agreed.",
  "answerTitle": "87% agreed, but guessed that only 63% of peers did",
  "explain": "87% of the men agreed that women should be allowed to work outside the home. On average they estimated that only 63% of the other men in their session agreed.",
  "implication": "To find out whether a change has support, survey private views anonymously and then share the true proportions with the group."
 },
 "dimant-polarizednorms-choice": {
  "scene": "A representative sample of US adults played a two-player game, each choosing a contribution from 0 to 4. First they saw how others had contributed: close together, widely spread or split between two extremes. Choosing 2 was the safe middle option.",
  "answerTitle": "Contributions split towards the two extremes",
  "explain": "With 1,203 US adults, Dimant and colleagues find that a polarized norm, with others split into two camps, produced far more spread-out contributions than a tight norm. The spread, measured as variance, was 2.68 against 1.26. People contributed either a lot or very little. When most others gave zero and the rest gave the maximum of four, 46% still contributed more than the safe middle option of two.",
  "implication": "Report the full spread of team behaviour, not only the average. When others are split into two camps, most people pick an extreme rather than the middle."
 },
 "biz05": {
  "scene": "Researchers hung a card on household doors showing the neighbourhood’s average electricity use. Some households were already more efficient than that average. For some of these, the card also carried a smiley face as a sign of approval.",
  "answerTitle": "A norm message can backfire",
  "explain": "Schultz and colleagues gave electricity feedback to 290 households in San Marcos, California. Efficient homes shown only the neighbourhood average raised their daily use from 10.15 to 11.13 kWh over the longer term. Adding the smiley face kept them at baseline.",
  "implication": "Any comparison with others should come with explicit approval if you want to praise customers who already do better than average. It is also worth piloting whether those below the norm drift upwards."
 },
 "bz08": {
  "scene": "Ten day nurseries in Israel recorded late collections for 20 weeks. From week 5, parents at six of the nurseries paid a fine of NIS 10 if they arrived 10 or more minutes late. The fine was dropped in week 17.",
  "answerTitle": "Lateness roughly doubled and did not fall back",
  "explain": "In Gneezy and Rustichini’s six fined nurseries, late collections settled at almost twice the earlier rate and stayed there after the fine ended. At nursery 1, one of the six, they rose from 7.25 a week before the fine to 15.25 after it ended. The four nurseries without a fine did not change.",
  "implication": "Before introducing a fine, ask whether it turns a social obligation into a fee that people are happy to pay."
 },
 "dimant-deviant-choice": {
  "scene": "In a lab game, one player was given money and decided how much to send back to the giver. Researchers added a small penalty for sending back too little, alone or with a message about what most others do or what most think is right. Complying was cheap in some sessions and costly in others.",
  "explain": "Bicchieri, Dimant and Xiao find that, with 418 University of Pennsylvania participants, the small penalty plus “most think it’s right” raised the share sent back from 28.7% with neither to 42.7%, but only when complying was cheap. When complying was costly, the penalty plus “most others comply” cut the share sent back from 36.5% with neither to 22.2%.",
  "implication": "When complying is costly, do not pair a small penalty with “most others comply”. When it is cheap, pair the penalty with the reason the rule is right."
 },
 "dimant-deterrence-choice": {
  "scene": "In a lab game, 296 people could cheat to earn money. Cheaters were caught and fined with a set probability. The researchers varied how quickly people learned the verdict and how quickly the fine followed.",
  "answerTitle": "Immediate or maximal delay worked best",
  "explain": "Among the 296 participants, deterrence did not rise or fall steadily with delay. Immediate delivery, with the verdict and the fine both at once, or maximal delay, with both pushed back as far as possible, deterred cheating and repeat cheating most.",
  "implication": "Deliver the verdict and the penalty on the same schedule. In this lab game, a quick verdict followed by a slow penalty was less effective."
 }
}
''')

ALLOWED = {'scene', 'answerTitle', 'explain', 'implication'}
changed = 0
for cid, fields in EDITS.items():
    for f, new in fields.items():
        assert f in ALLOWED, (cid, f)
        if C[cid][f] != new:
            print(f'{cid} {f}\n  before: {C[cid][f]}\n  after:  {new}'); C[cid][f] = new; changed += 1
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n')
print(changed, 'edits applied')
