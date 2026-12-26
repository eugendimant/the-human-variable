"""Loop 51 (26 Dec 2026): shorter and plainer wording that three fresh readers asked for. Idempotent."""
import json, pathlib
p = pathlib.Path(__file__).resolve().parents[1] / 'src/bank.json'; b = json.loads(p.read_text(encoding='utf-8')); D = {c['id']: c for c in b['challenges']}
c = D['civic-wallet-rank']; old, new = 'Before you tighten controls, ask how honest people already are.', 'Your staff may be more honest than your controls assume.'
c['stage']['takeaway'] = new; c['implication'] = c['implication'].replace(old, new)
D['dimant-proximity-estimate']['question'] = 'If people who saw nothing gave\u00a0100, how much did those who saw peers’ choices give?'
D['dimant-deviant-choice']['scene'] = 'Players were asked to send back part of an investor’s money, a small sum. Some faced a small fine for sending too little, a message on what most others do or think is right, or both.'
n = D['own-fix-poll']['keep']['notes']; n[3] = n[3].replace('on average of six', 'averaged over six')
p.write_text(json.dumps(b, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
