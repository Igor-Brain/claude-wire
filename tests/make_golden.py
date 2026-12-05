"""Regenerate tests/golden/*.json. Run only when a change in output is intended, and review the diff."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pipeline
out = _pipeline.run(); d = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'golden'); os.makedirs(d, exist_ok=True)
for k, v in out.items(): open(os.path.join(d, k + '.json'), 'w', encoding='utf-8').write(json.dumps(v, indent=1, ensure_ascii=False, sort_keys=True) + '\n')
print('golden written:', ', '.join(sorted(out)))
