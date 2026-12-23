"""Loop 45 (23 Dec 2026): the pages that may go when the class runs late, offered on the private screen (K). Idempotent."""
import json
from pathlib import Path
P = Path(__file__).resolve().parents[1] / 'src' / 'bank.json'
raw = P.read_text(encoding='utf-8'); d = json.loads(raw)
for x in d['presets']:
    if x['id'].startswith('cambridge-emba-2027'): x['spare'] = ['p10', 'p12', 'p15']
P.write_text(json.dumps(d, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
