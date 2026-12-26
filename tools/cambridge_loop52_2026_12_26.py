"""Loop 52 (26 Dec 2026): two more fresh readers. Decision 8 says who asks for the money, its projector picture names the fine alone, and the closing question fits a phone. Idempotent."""
import json, pathlib
p = pathlib.Path(__file__).resolve().parents[1] / 'src/bank.json'; b = json.loads(p.read_text(encoding='utf-8')); D = {c['id']: c for c in b['challenges']}
c = D['dimant-deviant-choice']; c['stage']['brief'] = ''; c['stage']['beside'] = 'Small fine alone: 34.4%. No other option clearly raised it.'
c['scene'] = 'An investor sent players a small sum and asked for half of it back. Some faced a small fine for sending back less, a message on what most others do or think is right, or both.'
D['own-fix-poll']['scene'] = 'Think of one rule, fine or message you plan to introduce at work, and name it.'
p.write_text(json.dumps(b, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
