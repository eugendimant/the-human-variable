"""Loop 33 (22 Dec 2026): one meaning per word (saw nothing, lateness, the face belongs to the card), the messages named in the last scene, one set of wallet figures. Idempotent."""
import json, pathlib
p = pathlib.Path(__file__).resolve().parents[1] / 'src/bank.json'; b = json.loads(p.read_text(encoding='utf-8')); D = {c['id']: c for c in b['challenges']}
c = D['civic-wallet-rank']; c['stage']['brief'] = ''; c['stage']['groups'][0]['label'] = 'Share reported in the US, UK and Poland'
D['civic-wallet-experts']['stage']['takeaway'] = 'Most economists missed the rise, so test before you roll out.'
c = D['dimant-proximity-estimate']
c['scene'] = 'University of Pennsylvania students played several rounds of a charity game. They could give to the charity, take from it or leave it alone. One group saw what peers had chosen in earlier rounds. Another group saw nothing.'
c['question'] = 'If the group that saw nothing gave 100, what did the other group give?'
c['stage']['question'] = 'If the group that saw nothing gave 100, what did the group that saw peers’ choices give?'
c['stage']['brief'] = 'Seeing peers take from the charity moved donations more than seeing peers give.'
c = D['dimant-polarizednorms-choice']; c['stage'].pop('cite', None)
D['mm-class-dilemma-ai-poll']['scene'] = 'Same car, same crossing. An AI assistant reports what people chose on the Moral Machine, a worldwide online platform:'
c = D['biz05']
c['scene'] = 'Cards on household doors showed the home’s own electricity use and the neighbourhood average. Some cards also had a face: a smiley face for homes below the average (light users) and a sad face for homes above it (heavy users).'
c['options'] = ['No face: light users used more', 'Sad face: heavy users used more', 'No face: heavy users used more', 'Smiley face: light users held steady']
c['implication'] = 'The neighbourhood average pushed households that used less than average up towards it. A smiley face as a sign of approval kept them at their earlier level. If you compare people, praise those already doing well, and pilot it first.'
c['stage']['takeaway'] = 'If you compare people, praise those already doing well.'
c = D['bz08']
c['title'] = 'Fines for late parents'
c['scene'] = 'Six day-care centres in Israel fined parents who came 10 or more minutes late. Lateness rose. Weeks later, the fine ended.'
c['forecast']['claim'] = 'Once the fine ended, lateness fell back to its earlier level.'
c['answerTitle'] = 'Lateness rose with the fine and stayed high after it ended'
c['explain'] = c['explain'].replace('late collections settled', 'lateness settled').replace('At centre 1, they rose', 'At centre 1, late parents rose')
c['stage']['brief'] = 'Across the six fined centres, lateness settled at almost twice the earlier rate.'
D['dimant-deviant-choice']['scene'] = 'Players chose how much of an investor’s money to send back. Sending enough (complying) was cheap in some rounds and costly in others. Some faced a small fine for sending too little. Some read that most others comply, or that most think it’s right.'
p.write_text(json.dumps(b, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
