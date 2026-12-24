"""Loop 49 (24 Dec 2026): the room answers the Riyadh design about itself. Each person says yes or no for themselves and guesses the share of the room,
the same two answers that Bursztyn, Gonzalez and Yanagizawa-Drott (2020) asked in sessions of about 30. It is not scored and stands outside the count of decisions and polls. Idempotent."""
import json
from pathlib import Path
P = Path(__file__).resolve().parents[1] / 'src' / 'bank.json'
d = json.loads(P.read_text(encoding='utf-8')); C = {c['id']: c for c in d['challenges']}
ID = 'room-mirror-poll'
new = {
    'id': ID, 'format': 'poll', 'classOnly': True, 'track': 'Culture & Society', 'concept': 'Misperceived norms', 'title': 'Now this room',
    'scene': 'The men in Riyadh sat in groups of about 30 and guessed what the others thought. Now it is your turn.',
    'question': 'If you are wrong in a meeting, do you want a colleague to say so there and then?', 'options': ['Yes', 'No'],
    'mirror': {'ask': 'What share of this room says yes?', 'label': 'What share of this room says yes?'},
    'answerTitle': 'What this room thinks, and what it guessed',
    'explain': 'The design follows the study in Riyadh: people say what they think themselves, then guess what the others in the room think.',
    'implication': 'Before you assume what your team thinks, ask in private.',
    'boundary': 'The answers of the people in this room.', 'sources': ['bursztyn20'],
    'follow': [{'q': 'What did the men in Riyadh do?', 'a': 'They answered in 17 sessions of about 30 people. Each said whether he agreed, and guessed how many others in his session did.'},
               {'q': 'What happened when they learned the true share?', 'a': 'Three to five months later, 16.2 per cent of wives in the informed group had applied for a job outside the home, against 5.8 per cent in the control group.'},
               {'q': 'How can I use this at work?', 'a': 'Ask the question anonymously, ask for a guess about the others, and show both figures to the team.'}],
    'study': {'design': 'A question to this room', 'n': 'Everyone who answers'}, 'theme': 'norms',
    'stage': {'takeaway': 'Before you assume what your team thinks, ask in private.', 'brief': '', 'note': 'The design follows'}}
if ID in C: C[ID].clear(); C[ID].update(new)
else: d['challenges'].insert(next(i for i, c in enumerate(d['challenges']) if c['id'] == 'misperceived-norms-support') + 1, new)
for p in d['presets']:
    if not p['id'].startswith('cambridge-emba-2027'): continue
    p['blurb'] = 'Eight decisions from seven published studies. The two moral polls and the two questions about the room are not scored.'
    if ID not in p['ids']: p['ids'].insert(p['ids'].index('misperceived-norms-support') + 1, ID)
    if ID not in p['show']:
        k = p['show'].index('p8') + 1; p['show'].insert(k, ID); c = p['clock']; own = p['show'].index('own-fix-poll')
        p['clock'] = c[:k] + [c[k]] + [x + 3 for x in c[k:own]] + c[own:]   # three minutes, taken from the closing conversation
for c in d['challenges']:
    if c['id'] == 'own-fix-poll': c['stage']['reminders'][1] = 'Riyadh, this room'
E = P.with_name('evidence.json'); ev = json.loads(E.read_text(encoding='utf-8'))
ev[ID] = [q for q in ev['misperceived-norms-support'] if '17 sessions of about 30' in q.get('quote', '') or 'from 5.8 percent to 16.2 percent' in q.get('quote', '') or 'three to five months later' in q.get('quote', '')]
E.write_text(json.dumps(ev, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
P.write_text(json.dumps(d, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
