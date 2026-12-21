"""Loop 20 (2026-12-21): wording and design fixes to the Cambridge decisions, idempotent. The energy study's sad face (Schultz et al. 2007, pp. 430 to 432) comes with its quotations."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]; bp, ep = R / 'src/bank.json', R / 'src/evidence.json'
B, E = json.loads(bp.read_text(encoding='utf-8')), json.loads(ep.read_text(encoding='utf-8')); C = {c['id']: c for c in B['challenges']}
SET = [
    ('civic-wallet-rank', 'explain', 'In the US, UK and Poland pooled, the share of wallets reported rose from 46% with no money to 61% with US$13.45 and 72% with US$94.15. Across all 40 countries together, money raised it from 40% to 51%.'),
    ('civic-wallet-experts', 'implication', 'Most economists missed the rise, although they were closer to the result than the other survey respondents. So test your own assumption before you roll out a control.'),
    ('civic-wallet-experts', 'stage.takeaway', 'Most economists missed the rise, so test before you roll out.'),
    ('dimant-proximity-estimate', 'question', 'If the group that saw no choices gave 100, how much did the other group give?'),
    ('dimant-proximity-estimate', 'implication', 'Showing people what their peers do can lower good behaviour, so test it first. Here, bad examples pulled harder than good ones. Test whether showing something personal about the others softens it. Here, showing who got a baseball question right did.'),
    ('dimant-proximity-estimate', 'boundary', 'Repeated giving game with University of Pennsylvania students. A third group also saw whether each member had answered a baseball question correctly.'),
    ('dimant-proximity-estimate', 'follow.0.q', 'Did showing who got a baseball question right help?'),
    ('dimant-proximity-estimate', 'follow.0.a', 'Yes. When people also saw who had answered a baseball question correctly, extra taking fell to 7.5 points (points were the game’s money), and seeing peers give raised donations by about 0.20 points per point given.'),
    ('dimant-proximity-estimate', 'follow.3.a', 'Yes. Both find that people copy bad examples more readily than good ones. Here, showing who had answered a baseball question correctly made good examples spread too. In the 2019 study, closeness to the observed peer amplified the spread of bad choices.'),
    ('dimant-proximity-estimate', 'stage.takeaway', 'Showing what peers do can lower good behaviour, so test it first.'),
    ('dimant-polarizednorms-choice', 'explain', 'With 1,203 US adults, Dimant and colleagues find that contributions were far more spread out after people saw others split into two camps than after they saw a tight norm. After two camps, most people preferred the extremes. The variance, a standard measure of spread, was 2.68 against 1.26, more than double.'),
    ('dimant-polarizednorms-choice', 'stage.caption', 'How spread out the contributions were (variance).'),
    ('biz05', 'scene', 'Cards on household doors showed the neighbourhood’s average electricity use. Some cards also had a face: a smiley face for homes below the average (light users), a sad face for homes above it (heavy users).'),
    ('biz05', 'options', ['Shown just the average, light users used more', 'The sad face made heavy users use more than before', 'Shown just the average, heavy users used more', 'A smiley face kept light users at their earlier level']),
    ('biz05', 'answerTitle', 'Light users went up when they were shown just the average'),
    ('biz05', 'explain', 'Schultz and colleagues gave electricity feedback to 290 households in San Marcos, California. Light users shown only the neighbourhood average raised their daily use from 10.15 to 11.13 kWh over the longer term. With a smiley face added they stayed at baseline. Heavy users who also got the sad face cut their use from 20.62 to 19.39 kWh a day.'),
    ('bz08', 'scene', 'Ten day-care centres in Israel recorded late collections for 20 weeks. From week 5, parents at six of the centres paid a fine of 10 Israeli shekels per child if they arrived 10 or more minutes late. Late collections rose. The fine was dropped in week 17.'),
    ('bz08', 'forecast', {'claim': 'Once the fine was dropped, late collections fell back to their earlier level.', 'truth': False}),
    ('bz13', 'forecast', {'claim': 'Where coworkers could not easily see who was more productive, unequal wages lowered output.', 'truth': True}),
    ('bz08', 'implication', 'Before introducing a fine, ask whether it turns a duty into a price that people simply pay.'),
    ('biz05', 'stage.takeaway', 'If you compare people, add a sign of approval for those doing better.'),
    ('mm-class-dilemma-ai-poll', 'stage.takeaway', 'An assistant that reports what most prefer also tells people what is normal.'),
    ('bz08', 'stage.takeaway', 'Before introducing a fine, ask whether it turns a duty into a price.'),
    ('bz08', 'chart.note', 'Late parents per week at centre 1, one of the six fined centres.'),
    ('dimant-deviant-choice', 'scene', 'An investor sends money to a second player, who decides how much to send back. Sending back too little could bring a small fine, alone or with a message about what most others do or what most think is right. With high stakes, sending back enough was costly. With low stakes, it was cheap.'),
    ('dimant-deviant-choice', 'explain', 'Bicchieri, Dimant and Xiao studied 418 participants. With low stakes, the small fine plus “most think it’s right” raised the share sent back from 28.7% to 42.7%. With high stakes, the fine plus “most others comply” cut it from 36.5% to 22.2%, while the small fine alone gave 36.8%, no increase.'),
    ('biz05', 'title', 'Energy use: light and heavy users'),
    ('dimant-deviant-choice', 'stage.groups', [{'rows': [['No fine, no message', 28.7], ['Fine + “most think it’s right”', 42.7]]}]),
    ('dimant-deviant-choice', 'stage.highlight', [0, 1]),
    ('dimant-deviant-choice', 'stage.caption', 'Share of money sent back, low stakes. No other option clearly raised it.'),
    ('dimant-polarizednorms-choice', 'stage.groups', [{'rows': [['Saw close agreement', 1.26], ['Saw two camps', 2.68]]}]),
    ('dimant-polarizednorms-choice', 'stage.highlight', [0, 1]),
    ('dimant-deviant-choice', 'implication', 'In this lab game, neither a small fine nor a message alone made people send back more, and the fine with “most others comply” cut it with high stakes. Test a message before you pair it with a fine.'),
]
def put(c, path, val):
    o = c; parts = path.split('.')
    for p in parts[:-1]: o = o[int(p)] if isinstance(o, list) else o[p]
    k = parts[-1]; old = o.get(k); o[k] = val; return old != val
n = sum(put(C[cid], path, val) for cid, path, val in SET)
have = {q.get('quote') for q in E['biz05']}
for q in json.loads((R / 'docs/audit/evidence_repair_A_2026_10_31.json').read_text(encoding='utf-8'))['biz06']['quotes']:
    if ('sad face' in q['quote'] or '19.39' in q['quote']) and q['quote'] not in have: E['biz05'].append(q); n += 1
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8'); ep.write_text(json.dumps(E, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
