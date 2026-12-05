"""Golden test: offline run on saved pages with a frozen clock must match tests/golden exactly."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pipeline
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'golden')
a = _pipeline.run(); b = _pipeline.run()
bad = 0
if a != b: print('FAIL determinism: two runs differ'); bad += 1
else: print('PASS determinism: two offline runs are identical')
for k in sorted(a):
    want = json.load(open(os.path.join(d, k + '.json'), encoding='utf-8'))
    got = json.loads(json.dumps(a[k], sort_keys=True))
    if got == want: print('PASS golden', k)
    else:
        bad += 1; print('FAIL golden', k)
        for i, (x, y) in enumerate(zip(json.dumps(want, indent=1, sort_keys=True).split('\n'), json.dumps(got, indent=1, sort_keys=True).split('\n'))):
            if x != y: print('  first difference at line %d:\n   golden: %s\n   got:    %s' % (i + 1, x, y)); break
sys.exit(1 if bad else 0)
