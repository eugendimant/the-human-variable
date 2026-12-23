"""Loop 42 (23 Dec 2026): the one-window show, and decision 6 becomes the study on being watched (Bolton, Dimant & Schmidt 2021), which leads into the keynote page
on watchers who agree. The energy cards stay in the bank. A second running order holds a replacement for decision 7, for a day when the fine at the day-care centres has already been told.
Idempotent."""
import json, pathlib
p = pathlib.Path(__file__).resolve().parents[1] / 'src/bank.json'; b = json.loads(p.read_text(encoding='utf-8')); D = {c['id']: c for c in b['challenges']}
def put(cid, **k):
    for f, v in k.items(): D[cid][f] = v
put('dimant-observability-choice', title='Being watched',
    scene='People online started with one dollar, and so did a charity. They could give to the charity or take from it. Some knew that another person would see what they did. That person could do nothing about it.',
    answerTitle='Being watched left the charity with less',
    explain='Bolton, Dimant and Schmidt ran this with 1,650 people online. The charity’s dollar shrank to $0.82 when nobody watched and to $0.72 when someone did. When people were first asked what others had done, it grew to $1.09, even though someone watched.',
    implication='Before you watch people, make the norm clear. In this study it was enough to ask people first what others had done.',
    boundary='A game online with small stakes: 1,650 people decided once whether to give to a charity or take from it.',
    forecast={'claim': 'Being watched left the charity with more money.', 'truth': False},
    stage={'takeaway': 'Before you watch people, make the norm clear.', 'brief': 'The charity’s dollar grew only when people were first asked what others had done.', 'caption': '', 'unit': '',
           'groups': [{'label': 'What became of the charity’s one dollar', 'rows': [['Not watched', 0.82, '$0.82'], ['Watched', 0.72, '$0.72'], ['Watched, and first asked what others did', 1.09, '$1.09']]}],
           'highlight': [0, 1], 'said': ['Said it left more', 'Said it did not']})
put('dimant-requiem-forecast',
    scene='People thought of a number, rolled a die and reported whether the two matched. A match paid a bonus and nobody could check. Some first read one of four true messages, such as “most people did not lie”.',
    answerTitle='None of the four honesty messages worked',
    explain='In this experiment with 1,200 US participants, honest reports would have shown a match 17% of the time. People reported 45% with no message and between 41% and 47% with the four messages, which is no clear difference.',
    implication='A message can leave the norm where it was. Before adding one to a form, test whether it changes what people believe others do.',
    forecast={'claim': 'At least one of the four messages reduced lying.', 'truth': False},
    stage={'takeaway': 'A message can leave the norm where it was.', 'brief': '', 'caption': '', 'unit': '%',
           'groups': [{'label': 'Matches people reported', 'rows': [['If all were honest', 17], ['No message', 45], ['Best of the four messages', 41]]}], 'highlight': [0, 2], 'said': ['Said one worked', 'Said none did']})
D['dimant-observability-choice']['chart'].update(labels=['Not watched', 'Watched', 'Watched, first asked about others'], values=[0.82, 0.72, 1.09], unit='', note='What became of the charity’s one dollar.')
f = D['dimant-observability-choice']['follow']; f[1]['a'] = 'Asking people first what others had done. That made the norm clear, and people then gave more.'; f[2]['a'] = 'Yes, being watched changed what they did. Alone, it rarely moved them in the direction one would hope for.'
E0 = 'cambridge-emba-2027'; P = {x['id']: x for x in b['presets']}; m = P[E0]
swap = lambda ids, a, z: [z if i == a else i for i in ids]
m['ids'] = swap(m['ids'], 'biz05', 'dimant-observability-choice')
m['show'] = ['p1', 'p2', 'p3', 'p4', 'p5', 'join', 'civic-wallet-rank', 'civic-wallet-experts', 'p6', 'dimant-proximity-estimate', 'p7', 'misperceived-norms-support', 'p8', 'p9', 'dimant-polarizednorms-choice',
             'mm-class-dilemma-poll', 'mm-class-dilemma-ai-poll', 'p10', 'p11', 'dimant-observability-choice', 'p12', 'p13', 'bz08', 'dimant-deviant-choice', 'p14', 'results', 'p15', 'p16', 'p17']
s = {**m, 'id': E0 + '-b', 'title': m['title'] + ', spare decision 7', 'ids': swap(m['ids'], 'bz08', 'dimant-requiem-forecast'), 'show': swap(m['show'], 'bz08', 'dimant-requiem-forecast')}
b['presets'] = [m if x['id'] == E0 else x for x in b['presets'] if x['id'] != s['id']] + [s]
p.write_text(json.dumps(b, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
ev = p.with_name('evidence.json'); e = json.loads(ev.read_text(encoding='utf-8')); L = e['dimant-requiem-forecast']
q = {'source': 'requiem20', 'quote': '45.1 46.7 44.9 41.4 45.0', 'location': 'JEBO 172, Figure 2: mean share of winning numbers reported (no message, then the four messages)'}
L2 = e['dimant-observability-choice']; q2 = {'source': 'observ21', 'quote': '−18.4 (SelfSig), −28.3 (SocSig), +9.3 (SocSig BE): average total change (%) in charity account, so one dollar becomes 0.82, 0.72 and 1.09', 'location': 'JEBO 191, Table 4, endowment of $1 (Section 3.2)'}
if q2['quote'] not in [x['quote'] for x in L2]: L2.append(q2); ev.write_text(json.dumps(e, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
if q['quote'] not in [x['quote'] for x in L]: L.append(q); ev.write_text(json.dumps(e, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
