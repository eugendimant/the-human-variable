"""Loop 44 (23 Dec 2026): four situations cut to a quicker read, the study behind each closing question on the wall, and the timetable in minutes after the start. Idempotent."""
import json, pathlib
p = pathlib.Path(__file__).resolve().parents[1] / 'src/bank.json'; b = json.loads(p.read_text(encoding='utf-8')); D = {c['id']: c for c in b['challenges']}
c = D['dimant-proximity-estimate']
c['scene'] = 'Students could give to a charity or take from it. Some saw what their peers had chosen. Others saw nothing.'
c['question'] = 'If donations were 100 without seeing peers, what were they after seeing them?'
c = D['dimant-polarizednorms-choice']
c['scene'] = 'US adults could put 0 to 4 into a shared pot. First they saw what others had put in: similar amounts, or two camps at the extremes.'
c['options'][2] = 'Like those who saw similar amounts'; c['stage']['groups'][0]['rows'][0][0] = 'Saw similar amounts'
D['dimant-observability-choice']['scene'] = 'People online and a charity each had one dollar. People could give to the charity or take from it. Some were watched by someone who could do nothing about it.'
D['dimant-deviant-choice']['scene'] = 'Players chose how much of an investor’s money to send back. Sending enough cost them little. Some faced a small fine, a message about others, or both.'
c = D['mm-class-dilemma-poll']; c['explain'] = c['explain'].replace(' The bars show this room only.', '')
D['own-fix-poll']['stage']['reminders'] = ['petrified wood, two camps', 'Riyadh, “most think it’s right”', 'a set minimum', 'late parents']   # word for word page 16 of the slides
CLOCK = {'p1': 0, 'p2': 1, 'p3': 4, 'p4': 5, 'p5': 8, 'join': 9, 'civic-wallet-rank': 11, 'civic-wallet-experts': 14, 'p6': 18, 'dimant-proximity-estimate': 21, 'p7': 24, 'misperceived-norms-support': 26,
         'p8': 29, 'p9': 31, 'dimant-polarizednorms-choice': 33, 'mm-class-dilemma-poll': 37, 'mm-class-dilemma-ai-poll': 39, 'p10': 41, 'p11': 42, 'dimant-observability-choice': 45, 'p12': 48, 'p13': 50,
         'bz08': 52, 'dimant-requiem-forecast': 52, 'dimant-deviant-choice': 55, 'p14': 58, 'results': 60, 'p15': 65, 'p16': 68, 'own-fix-poll': 70, 'p17': 88}
for x in b['presets']:
    if x['id'].startswith('cambridge-emba-2027'): x['clock'] = [CLOCK[i] for i in x['show']]
p.write_text(json.dumps(b, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
