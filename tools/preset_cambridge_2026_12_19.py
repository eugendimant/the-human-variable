"""Session sequence for the Cambridge Judge EMBA live class (12 February 2027). Idempotent.

Stored under the bank key `presets`, not `paths`: a preset is an instructor's running order for a live class.
Keeping it out of `paths` leaves the home page, the path counts in README and the handover, and the path gates
(tests/test_bank.py) exactly as they were. It carries two forecasts that are both true, which the path gate
`test_paths_mix_true_and_false_forecasts` would reject for a self-paced path; in a live class the instructor
reveals each one before the next opens, so a fixed answer cannot be learned within the sequence."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text())
PRESET = {
    'id': 'cambridge-emba-2027',
    'title': 'Rules, messages and incentives',
    'blurb': 'Lost wallets, open dashboards, energy reports and late fines: when a rule, a message or an incentive changes what people do, and when it backfires.',
    'edition': 'cambridge',
    'audience': 'Executive MBA, Cambridge Judge Business School',
    # one decision at a time, interleaved with the lecture (owner, 2026-12-19)
    'ids': ['civic-wallet-rank', 'civic-wallet-experts', 'dimant-proximity-estimate', 'misperceived-norms-support', 'dimant-polarizednorms-choice',
            'biz05', 'bz08', 'dimant-deviant-choice', 'dimant-deterrence-choice'],
}
ids = {c['id'] for c in B['challenges']}
missing = [i for i in PRESET['ids'] if i not in ids]
assert not missing, missing
B['presets'] = [p for p in B.get('presets', []) if p['id'] != PRESET['id']] + [PRESET]
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n')
print('preset', PRESET['id'], len(PRESET['ids']), 'decisions')
