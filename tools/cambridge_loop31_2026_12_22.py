"""Loop 31 (22 Dec 2026): two study pictures carry their whole headline. Idempotent."""
import json, pathlib
p = pathlib.Path(__file__).resolve().parents[1] / 'src/bank.json'; b = json.loads(p.read_text(encoding='utf-8')); D = {c['id']: c for c in (b.get('challenges') or b.get('items'))}
s = D['dimant-deviant-choice']['stage']
s['groups'][0]['label'] = 'Share sent back, after a fine plus “most think it’s right”'
s['pairs'] = [['When complying was costly', 36.5, 31.6], ['When complying was cheap', 28.7, 42.7]]
s['caption'] = ''
s = D['civic-wallet-experts']['stage']
s['groups'] = [{'label': 'What 279 economists predicted', 'rows': [['A fall', 49], ['A rise', 29]]}]; s['highlight'] = [0, 1]; s['caption'] = ''; s['unit'] = '%'
s = D['dimant-polarizednorms-choice']['stage']
s['groups'][0]['label'] = 'How far apart contributions were'; s['caption'] = 'The variance more than doubled, from 1.26 to 2.68.'
p.write_text(json.dumps(b, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
