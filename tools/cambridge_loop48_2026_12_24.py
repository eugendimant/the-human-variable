"""Loop 48 (24 Dec 2026): the closing question asks for the fix by name, decision 8 says what its two messages are about, and the page to keep gives one result for each question.
Decision 8 also shows the fine alone (34.4 per cent, Bicchieri, Dimant and Xiao 2021, section 4.3), which half of a room may choose. Idempotent."""
import json
from pathlib import Path
P = Path(__file__).resolve().parents[1] / 'src' / 'bank.json'
d = json.loads(P.read_text(encoding='utf-8')); C = {c['id']: c for c in d['challenges']}
own = C['own-fix-poll']
own['scene'] = 'Think of one rule, fine or message you introduced at work. Name it on your laptop.'
own['keep']['notes'] = ['The sign that reported theft saw 7.92 of 100 pieces stolen. “Please don’t” saw 1.67.',
                        'Husbands saw that most men agreed. Wives’ job applications rose from 5.8% to 16.2%.',
                        'A low minimum cut average effort from 25.1 to 12.2.',
                        'Late parents rose from 8.0 to 16.4 a week under the fine, on average of six day-care centres.']
C['dimant-deviant-choice']['scene'] = 'Players chose how much of an investor’s money to send back. Sending enough cost them little. Some faced a small fine, a message on what most others do or think is right, or both.'
C['dimant-deviant-choice']['keep'] = 'When complying was costly, the fine plus “most others comply” cut the share sent back from 36.5% to 22.2%. Test the message before you pair it with a fine.'
st = C['dimant-deviant-choice']['stage']; st['groups'][0]['rows'][2:] = [['Small fine alone', 34.4]]; st['brief'] = 'The small fine alone gave 34.4%, against 28.7% with no fine and no message. That is no clear rise.'
V = [8.0, 16.4, 18.7]   # the simple average of the six fined centres in Table 2 of Gneezy and Rustichini (2000), checked against the weekly counts of Table 1
dc = C['bz08']; g = dc['stage']['groups'][0]; g['label'] = 'Late parents per week, average of six centres'; dc['chart']['values'] = V; dc['chart']['note'] = 'Late parents per week, average of the six fined centres.'
for r, v in zip(g['rows'], V): r[1:] = [v, f'{v:.1f}']
x = C['dimant-deviant-choice']; x['explain'] = x['explain'].replace('No other option clearly raised it.', 'The fine alone gave 34.4%, and no other option clearly raised it.')
dc['explain'] = 'In Gneezy and Rustichini’s six fined centres, late parents rose from 8.0 a week on average to 16.4 while the fine applied, and to 18.7 after it ended. Four centres without a fine did not change.'
C['mm-class-dilemma-ai-poll']['stage']['takeaway'] = 'Test what an AI message does before you use it.'   # true whatever the room did
C['mm-class-dilemma-ai-poll']['implication'] = 'An AI that reports what people prefer can shift choices. Test what such a message does before you use it.'
own['keep']['read'][1][1] = 'Thiel, Bonner, Bush, Welsh & Garud (2022), Harvard Business Review.'
E = P.with_name('evidence.json'); e = json.loads(E.read_text(encoding='utf-8')); row = {
    'source': 'gneezy00', 'location': 'J. Legal Studies 29(1), Table 2, the six fined centres, weeks 1-4, 5-16 and 17-20',
    'printed': 'Table 2: center 1: 7.25, 12.5, 15.25; center 2: 5.25, 12.2, 13.25; center 3: 8.5, 16.8, 22; center 4: 9, 19.1, 20.25; center 5: 11.75, 24.6, 29.5; center 6: 6.25, 13.1, 12. Simple averages, own calculation: 8.0, 16.4, 18.7'}
if row not in e['bz08']: e['bz08'].append(row); E.write_text(json.dumps(e, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
P.write_text(json.dumps(d, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
