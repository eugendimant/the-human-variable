"""Loop 43 (23 Dec 2026): easier reading for the decision on two camps and the decision on the small fine (one situation, four short options), and one unscored closing question
in which everyone names the question they wish they had asked first about a fix of their own. Idempotent."""
import json, pathlib
p = pathlib.Path(__file__).resolve().parents[1] / 'src/bank.json'; b = json.loads(p.read_text(encoding='utf-8')); D = {c['id']: c for c in b['challenges']}
c = D['dimant-polarizednorms-choice']
c['scene'] = 'US adults played in pairs. Each could put 0 to 4 into a shared pot. First they saw what others had put in: amounts close together, or two camps at the extremes.'
c['options'][2] = 'Like those who saw amounts close together'
c['stage']['groups'][0]['rows'][0][0] = 'Saw amounts close together'
c = D['dimant-deviant-choice']
c['scene'] = 'Players held an investor’s money and chose how much to send back. Sending back enough to comply cost them little. Some faced a small fine, a message about others, or both.'
c['options'] = ['Small fine plus “most others comply”', 'Small fine alone', 'Small fine plus “most think it’s right”', 'A message alone']; c['answer'] = 2
c['answerTitle'] = 'A small fine plus “most think it’s right” helped'
c = D['dimant-observability-choice']; M = 'Before you watch people, bring the norm to mind.'
c['implication'] = M + ' In this study it was enough to ask people first what others had done.'; c['stage']['takeaway'] = M
for k, a, z in (('explain', ' ran this with ', ' ran this online.'), ('boundary', 'small stakes: ', 'small stakes. People decided once')):   # the three groups shown hold fewer people than the 1,650 of all eight groups
    i = c[k].find(a)
    if '631' in c[k] or '1,650' in c[k]: c[k] = c[k][:i] + (z + c[k][c[k].index(' online.', i) + 8:] if k == 'explain' else z + c[k][c[k].index(' decided once', i) + 13:])
c = D['mm-class-dilemma-ai-poll']; M = 'An AI that reports what people prefer can shift choices.'
c['stage']['takeaway'] = M; c['implication'] = M + ' Test what such a message does before you deploy it.'
FOUR = ['What does it say others do?', 'What does it say others approve of?', 'Could people push back?', 'Does it turn a duty into a price?']   # word for word the four questions on page 16 of the slides
own = {
 'id': 'own-fix-poll', 'format': 'poll', 'classOnly': True, 'own': True, 'track': 'Business', 'concept': 'Side effects before launch', 'title': 'Your own fix',
 'scene': 'Think of one rule, fine or message you introduced at work.', 'question': 'Which question do you wish you had asked?', 'options': FOUR,
 'answerTitle': 'What you wish you had asked',
 'explain': 'These questions come from the studies in this session.', 'implication': 'Before your next launch, ask all four.',
 'boundary': 'The answers of the people in this room.', 'sources': ['gneezy00'],
 'follow': [{'q': 'Why would people push back?', 'a': 'Psychologists call it reactance. People push back when they feel that their freedom to choose is being taken away.'},
            {'q': 'What others do or what they approve of?', 'a': 'A descriptive norm is what most people do. An injunctive norm is what most people approve of.'},
            {'q': 'How can a duty become a price?', 'a': 'In the day-care study, parents came late more often once lateness had a fine, and it stayed that way after the fine ended.'}],
 'study': {'design': 'A question to this room', 'n': 'Everyone who answers'}, 'theme': 'norms', 'stage': {'takeaway': '', 'brief': ''}}
if 'own-fix-poll' in D: D['own-fix-poll'].clear(); D['own-fix-poll'].update(own)
else: b['challenges'].insert(b['challenges'].index(D['mm-class-dilemma-ai-poll']) + 1, own)
for x in b['presets']:
    if x['id'].startswith('cambridge-emba-2027'):
        if 'own-fix-poll' not in x['ids']: x['ids'].append('own-fix-poll')
        if 'own-fix-poll' not in x['show']: x['show'].insert(x['show'].index('p17'), 'own-fix-poll')
p.write_text(json.dumps(b, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
