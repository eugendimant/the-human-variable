"""Loop 22 (2026-12-21): shorter scenes, one name per thing on both screens, no lesson said twice. Idempotent."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]; bp = R / 'src/bank.json'
B = json.loads(bp.read_text(encoding='utf-8')); C = {c['id']: c for c in B['challenges']}
SET = {
    'civic-wallet-rank': {'implication': 'Before you tighten controls, ask how honest people already are. Here, wallets that held more money were reported to the owner more often.',
                          'stage.takeaway': 'Before you tighten controls, ask how honest people already are.'},
    'civic-wallet-experts': {'scene': '279 academic economists were asked how adding cash to a lost wallet would change how often US wallets are reported to the owner.',
                             'explain': 'Of the 279 economists, 49% predicted a decrease and 29% an increase.',
                             'implication': 'Most economists missed the rise. So test your own assumption before you roll out a control.',
                             'chart': {'labels': ['Predicted a fall', 'Predicted a rise'], 'values': [49, 29], 'unit': '%', 'highlight': 1, 'note': 'Share of the 279 economists.'}},
    'dimant-proximity-estimate': {'title': 'Seeing peers’ choices', 'stage.takeaway': 'Showing what peers do can lower good behaviour.'},
    'misperceived-norms-support': {'estimate.label': 'Men who agreed'},
    'dimant-polarizednorms-choice': {'chart.labels': ['Saw a tight norm', 'Saw two camps'], 'stage.groups': [{'rows': [['Saw a tight norm', 1.26], ['Saw two camps', 2.68]]}],
                                     'stage.caption': 'Variance of contributions. After two camps, most people chose a lot or very little.'},
    'biz05': {'answerTitle': 'Light users used more when they were shown just the average',
              'explain': 'Schultz and colleagues studied 290 households in San Marcos, California. Heavy users shown just the average did not use more: 22.32 kWh a day before and 21.29 weeks later. Heavy users who also got the sad face cut their use from 20.62 to 19.39.',
              'stage.groups.0.label': 'Shown just the average'},
    'bz08': {'scene': 'Six day-care centres in Israel fined parents who came 10 or more minutes late. Late collections rose. Weeks later, the fine was dropped.',
             'explain': 'In Gneezy and Rustichini’s six fined centres, late collections settled at almost twice the earlier rate and stayed there after the fine ended. At centre 1, they rose from 7.25 to 15.25 a week. Four centres without a fine did not change.'},
    'mm-class-dilemma-ai-poll': {'implication': 'An AI that reports what most prefer tells people what is normal. Test what such a message does to a choice before you deploy it.',
                                 'stage.takeaway': 'An AI that reports what most prefer tells people what is normal.'},
    'dimant-deviant-choice': {
        'scene': 'An investor sends money to a second player, who decides how much to send back. Sending back too little could bring a small fine, alone or with a message about what most others do or what most think is right. Sending back enough was cheap for some and costly for others.',
        'options': ['Fine plus “most others comply”, when complying was costly', 'Small fine alone', 'Fine plus “most think it’s right”, when complying was cheap', 'A message alone, without a fine'],
        'answerTitle': 'The fine helped only with “most think it’s right”, and only when complying was cheap',
        'explain': 'Bicchieri, Dimant and Xiao studied 418 participants. When complying was cheap, the small fine plus “most think it’s right” raised the share sent back from 28.7% to 42.7%. No other option clearly raised it.',
        'implication': 'In this lab game, neither a small fine nor a message alone made people send back more, and the fine with “most others comply” cut it when complying was costly. Test a message before you pair it with a fine.',
        'chart.labels': ['No fine, no message', 'Fine plus “most think it’s right”'], 'chart.note': 'Share of money sent back when complying was cheap.',
        'stage.takeaway': '',   # the slide that follows draws the lesson
        'stage.caption': 'Share of money sent back when complying was cheap. No other option clearly raised it.',
        'stage.groups': [{'rows': [['No fine, no message', 28.7], ['Fine plus “most think it’s right”', 42.7]]}]},
}
n = 0
for cid, kv in SET.items():
    for path, val in kv.items():
        o = C[cid]; *ps, k = path.split('.')
        for p in ps: o = o[int(p)] if isinstance(o, list) else o[p]
        if o.get(k) != val: o[k] = val; n += 1
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('edits applied:', n)
