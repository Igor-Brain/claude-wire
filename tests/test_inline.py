"""The seam-free fallback copy must be exactly what tools/make_inline.py generates, and its gate must behave like cm.py's."""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
import _pipeline, make_inline
ROOT = _pipeline.ROOT
src = open(os.path.join(ROOT, 'cm.py'), encoding='utf-8').read()
bad = 0
def check(name, ok, detail=''):
    global bad
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '  ' + detail)); bad += 0 if ok else 1
committed = open(os.path.join(ROOT, 'inline', 'cm_inline.py'), encoding='utf-8').read()
check('committed inline copy equals the generated one', committed == make_inline.make(src))
check('inline copy has no test seams', 'CM_' not in committed and 'MDIR' not in committed)
import difflib
changed = [l for l in difflib.unified_diff(src.splitlines(), committed.splitlines(), lineterm='', n=0) if l[:1] in '+-' and l[:3] not in ('+++', '---')]
check('inline differs from cm.py by seam lines only (%d changed lines)' % len(changed), len(changed) <= 40, '\n'.join(changed[:60]))
H = {'s%d' % i: '%016x' % i for i in range(1, 8)}
for name, files, logged, prev, code in [
    ('valid state', ['cm-run-20261204T1842Z-n1.json'], '#FILE\tcm-run-20261204T1842Z-n1.json\nhttps://x.test/a\tA\n', H, 0),
    ('empty file list', [], '', {}, 3)]:
    home = tempfile.mkdtemp(prefix='cmi-'); os.makedirs(home + '/work'); os.makedirs(home + '/monitor')
    _pipeline.write_state(home, files, logged, prev)
    p = os.path.join(home, 'inline_cm.py'); open(p, 'w', encoding='utf-8').write(make_inline.make(src, root=home, now=_pipeline.NOW))
    r = subprocess.run([sys.executable, '-I', p, 'gate'], capture_output=True, text=True, timeout=60)
    check('inline gate, ' + name, r.returncode == code, 'exit %s %s' % (r.returncode, r.stdout[:200] + r.stderr[-200:]))
sys.exit(1 if bad else 0)
