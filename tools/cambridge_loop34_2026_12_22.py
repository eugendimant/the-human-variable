"""Loop 34 (22 Dec 2026): two shorter scenes, and the last one says that some players got a fine and a message together. Idempotent."""
import json, pathlib
p = pathlib.Path(__file__).resolve().parents[1] / 'src/bank.json'; b = json.loads(p.read_text(encoding='utf-8')); D = {c['id']: c for c in b['challenges']}
D['biz05']['scene'] = 'Cards on household doors compared each home’s electricity use with the neighbourhood average. Some cards added a smiley face for light users and a sad face for heavy users.'
D['dimant-deviant-choice']['scene'] = 'Players chose how much of an investor’s money to send back. Sending enough (complying) was cheap in some rounds and costly in others. Some faced a small fine, some read what most others do or think is right, and some got both.'
D['dimant-deviant-choice']['question'] = 'What clearly raised the share sent back?'
p.write_text(json.dumps(b, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
