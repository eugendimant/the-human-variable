"""Loop 47 (23 Dec 2026): the show goes from page 4 straight to the joining screen, and the page the students keep helps with their course assignment. Idempotent."""
import json
from pathlib import Path
P = Path(__file__).resolve().parents[1] / 'src' / 'bank.json'
d = json.loads(P.read_text(encoding='utf-8'))
for x in d['presets']:
    if x['id'].startswith('cambridge-emba-2027') and 'p5' in x['show']:
        k = x['show'].index('p5'); del x['show'][k]; del x['clock'][k + 1]   # the joining screen takes over the slot of page 5
own = next(c for c in d['challenges'] if c['id'] == 'own-fix-poll')
own['keep'] = {
    'design': [['Design and pretest', 'Questions 1 and 2 show what your message says about other people. Pretest two versions of it.'],
               ['Implementation', 'Questions 3 and 4 point to reactance and side effects. Name one of each and how you would measure it.']],
    'read': [['Nudging with care: The risks and benefits of social information', 'Bicchieri & Dimant (2022), Public Choice.', 'https://doi.org/10.1007/s11127-019-00684-6'],
             ['Monitoring employees makes them more likely to break rules', 'Bonner, Thiel, Bush, Welsh & Garud (2022), Harvard Business Review.', 'https://hbr.org/2022/06/monitoring-employees-makes-them-more-likely-to-break-rules']]}
next(c for c in d['challenges'] if c['id'] == 'dimant-deviant-choice')['keep'] = 'Test the message before you pair it with a fine.'
P.write_text(json.dumps(d, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
