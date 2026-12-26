"""Loop 50 (26 Dec 2026): the page on imposed and chosen rules takes the place of the page on watchers, after the small fine, so that no slide gives away a decision. Idempotent."""
import json, pathlib
p = pathlib.Path(__file__).resolve().parents[1] / 'src/bank.json'; b = json.loads(p.read_text(encoding='utf-8')); D = {c['id']: c for c in b['challenges']}
c = D['own-fix-poll']   # its reminders are word for word page 16 of the slides
c['stage']['reminders'][1:3] = ['Riyadh, a group vote', 'a minimum, being watched']
# the closing question looks ahead: the people in the room are about to go back to work
c.update(scene='Think of one rule, fine or message you plan to introduce at work. Name it on your laptop.', question='Which question will you ask first?', answerTitle='What you will ask first')
c['keep']['notes'][1:3] = ['Husbands saw that most men agreed, and wives’ job applications rose from 5.8% to 16.2%. A small fine got 38% of people’s points when it was imposed and 64% when the group had voted for it.', 'A low minimum cut average effort from 25.1 to 12.2. Being watched left a charity with $0.72 of its dollar, against $0.82.']
# one box for each study: the projector drops the line where the headline or the next page already says it, the laptops keep it
for i in ('civic-wallet-experts', 'dimant-proximity-estimate', 'mm-class-dilemma-ai-poll'):
    d = D[i]; d['keep'] = d['stage']['takeaway'] or d['keep']; d['stage']['takeaway'] = ''
D['dimant-proximity-estimate']['question'] = 'Say people who saw nothing gave\u00a0100. How much did those who saw peers’ choices give?'
D['dimant-deviant-choice'].update(scene='Players held an investor’s money and were asked to send some back. Doing so cost them little. Some faced a small fine for sending too little, a message on what most others do or think is right, or both.')
s = D['dimant-deviant-choice']['stage']; s['groups'][0]['label'] = 'Share sent back when complying was cheap'
s['groups'][0]['rows'][2] = ['Fine plus “most others comply”', 32.1]; s['brief'] = 'The fine alone gave 34.4% and the fine plus “most others comply” 32.1%. Neither is a clear rise on 28.7%.'
D['dimant-deviant-choice']['explain'] = D['dimant-deviant-choice']['explain'].replace('The fine alone gave 34.4%. No', 'The fine alone gave 34.4%, and the fine plus “most others comply” 32.1%. No')
o = D['dimant-observability-choice']; o['stage']['takeaway'] = 'Before you watch people, ask them what others do.'; o['implication'] = 'Before you watch people, ask them what others do. In this study it was enough to ask people first what others had done.'
D['dimant-polarizednorms-choice']['scene'] = D['dimant-polarizednorms-choice']['scene'].replace('put 0 to 4 into', 'put 0 to 4 tokens into')
CLOCK = {'p12': 51, 'bz08': 53, 'dimant-requiem-forecast': 53, 'dimant-deviant-choice': 56, 'p13': 59, 'p14': 61, 'results': 64, 'p15': 69}
for x in b['presets']:
    if not x['id'].startswith('cambridge-emba-2027'): continue
    old = dict(zip(x['show'], x['clock'])); i = x['show'].index('dimant-observability-choice'); j = x['show'].index('results'); d7 = next(q for q in x['show'] if q in ('bz08', 'dimant-requiem-forecast'))
    x['show'][i + 1:j] = ['p12', d7, 'dimant-deviant-choice', 'p13', 'p14']; x['clock'] = [CLOCK.get(q, old[q]) for q in x['show']]; x['spare'] = ['p9', 'p10', 'p15']
p.write_text(json.dumps(b, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
