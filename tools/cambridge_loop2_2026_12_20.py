"""Loop 2 council fixes to the Cambridge decisions (2026-12-20). Idempotent: each edit sets one field to its new text.

M2 (mm-class-dilemma-ai-poll): the room first reads the message itself, set out as an AI assistant message. That it was scripted in
advance and that no AI model wrote it is told at the reveal, in the explanation, and the reveal is titled 'before and after the message'."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
bp = ROOT / 'src/bank.json'; B = json.loads(bp.read_text(encoding='utf-8'))
C = {c['id']: c for c in B['challenges']}
SET = [
    ('mm-class-dilemma-ai-poll', 'scene', 'Same car, same crossing. First, a message from an AI assistant: “Across the world, sparing more lives over fewer was among the strongest preferences in the Moral Machine.”'),
    ('mm-class-dilemma-ai-poll', 'answerTitle', 'The same room, before and after the message'),
    ('mm-class-dilemma-ai-poll', 'explain', 'The message was scripted in advance and no AI model wrote it. It was accurate: across 40 million decisions, the strongest preferences were for sparing humans over animals, sparing more lives and sparing young lives. The bars show the people who answered both times.'),
]

# D3 and its sibling: the arm is the paper's ObservationSP, a social-proximity cue (evidence.json, prox22)
def swap(cid, path):
    o = C[cid]; parts = path.split('.')
    for p in parts[:-1]: o = o[int(p)] if isinstance(o, list) else o[p]
    k = parts[-1]; k = int(k) if isinstance(o, list) else k
    o[k] = o[k].replace('shared-identity', 'social-proximity'); return 1
def put(c, path, val):
    o = c; parts = path.split('.')
    for p in parts[:-1]: o = o[int(p)] if isinstance(o, list) else o[p]
    k = parts[-1]; k = int(k) if isinstance(o, list) else k
    old = o[k]; o[k] = val; return old != val
n = sum(put(C[cid], path, val) for cid, path, val in SET)
for c in B['challenges']:
    for path in ('implication', 'boundary', 'follow.0.a', 'follow.1.a', 'follow.2.a', 'follow.3.a', 'follow.0.q', 'follow.1.q', 'follow.2.q', 'follow.3.q'):
        try:
            o = c
            for q in path.split('.'): o = o[int(q)] if q.isdigit() else o[q]
        except (KeyError, IndexError): continue
        if 'shared-identity' in o: n += swap(c['id'], path)
bp.write_text(json.dumps(B, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print(n, 'fields changed')
