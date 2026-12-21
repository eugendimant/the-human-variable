"""Loop 15 council fix to the Cambridge decisions (2026-12-21). Idempotent.
D8: the manager sentence uses only the wording of the abstract in src/evidence.json ("in isolation, neither weak punishment nor empirical/normative information increase prosocial, reciprocal behavior")."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text(encoding='utf-8'))
C = {c['id']: c for c in B['challenges']}
C['dimant-deviant-choice']['implication'] = ('In this lab game, neither a small fine nor a message alone raised reciprocal behaviour, and the fine with “most others comply” cut it with high stakes. '
                                             'Test a message before you pair it with a fine.')
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
