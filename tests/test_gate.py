"""Fail-closed log gate: an incomplete log carried into the sandbox must stop the run before any summaries are written."""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pipeline
from _pipeline import write_state, ROOT, NOW
H = {'s%d' % i: ('%016x' % (i * 977)) for i in range(1, 8)}
F1, F2 = 'cm-run-20261204T1842Z-n3.json', 'cm-run-20261204T1940Z-n3-g1.json'
OLD = 'cm-run-20261120T0000Z-n1-g1.json'
MD = 'run-2026-12-04-1207.md'
def lines(n, tag='a'): return ''.join('https://example.com/%s%d\tTitle %s %d\n' % (tag, i, tag, i) for i in range(n))
bad = [0]
def env(home, **kw):
    e = dict(os.environ, CM_HOME=home, CM_NOW=NOW, CM_OFFLINE='1'); e.pop('CM_FIXTURES', None); e.pop('CM_STATE_OPTIONAL', None); e.update(kw); return e
def cm(home, *args, **kw):
    return subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'cm.py')] + list(args), env=env(home, **kw), capture_output=True, text=True, timeout=300)
def fresh():
    h = tempfile.mkdtemp(prefix='cmg-'); os.makedirs(h + '/work'); os.makedirs(h + '/monitor'); return h
def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '  ' + detail)); bad[0] += 0 if ok else 1
def expect(name, files, logged, prev, code, word=None, **kw):
    h = fresh(); write_state(h, files, logged, prev); r = cm(h, 'gate', **kw)
    ok = r.returncode == code and (word is None or word in r.stdout)
    check(name, ok, 'exit %s, out: %s' % (r.returncode, r.stdout.strip()[:300]))
    return h
P = dict(H, files=[F1])
expect('valid state passes', [F1], '#FILE\t%s\n%s' % (F1, lines(3)), dict(H), 0, 'STATE_OK')
expect('files.txt missing fails', None, '#FILE\t%s\n%s' % (F1, lines(3)), dict(H), 3, 'files.txt is missing')
expect('files.txt empty fails (the observed failure)', [], '', {}, 3, 'files.txt is empty')
expect('listed file without header fails', [F1, MD], '#FILE\t%s\n%s' % (F1, lines(3)), dict(H), 3, 'no #FILE header')
expect('short item count fails', [F1], '#FILE\t%s\n%s' % (F1, lines(2)), dict(H), 3, 'should hold 3 items')
expect('longer count only warns', [F1], '#FILE\t%s\n%s' % (F1, lines(4)), dict(H), 0, 'STATE_WARNING')
expect('lines before first header fail', [F1], lines(1) + '#FILE\t%s\n%s' % (F1, lines(3)), dict(H), 3, 'before any #FILE')
expect('empty prev.json fails', [F1], '#FILE\t%s\n%s' % (F1, lines(3)), {}, 3, 'no valid 16-character hash')
expect('malformed hash fails', [F1], '#FILE\t%s\n%s' % (F1, lines(3)), dict(H, s4='xyz'), 3, 's4')
expect('old md file is exempt from counts', [F1, MD], '#FILE\t%s\n%s#FILE\t%s\n' % (F1, lines(3), MD), dict(H), 0, 'STATE_OK')
expect('only md files need no prev.json', [MD], '#FILE\t%s\n%s' % (MD, lines(5)), False, 0, 'STATE_OK')
two = '#FILE\t%s\n%s#FILE\t%s\n%s' % (F1, lines(3), F2, lines(3, 'b'))
expect('gated newest needs files list', [F1, F2], two, dict(H), 3, 'state_files')
expect('chain ok when every recent file is listed', [F1, F2], two, dict(H, files=[F1]), 0, 'STATE_OK')
expect('chain fails when a recent file is missing from the listing', [F2], '#FILE\t%s\n%s' % (F2, lines(3, 'b')), dict(H, files=[F1, F2]), 3, 'lacks')
expect('chain ignores files older than 7 days', [F2], '#FILE\t%s\n%s' % (F2, lines(3, 'b')), dict(H, files=[OLD, F2]), 0, 'STATE_OK')
expect('test seam bypasses the gate', [], '', {}, 0, None, CM_STATE_OPTIONAL='1')
# structural: a failed gate leaves nothing for list/new/build to use
h = fresh(); write_state(h, [], '', {})
for f in ('listing.json', 'new.json', 'run.json'): open(h + '/work/' + f, 'w').write('{}')
cm(h, 'fetch'); r2 = cm(h, 'list'); r3 = cm(h, 'new'); r4 = cm(h, 'build', 'm')
left = [f for f in ('listing.json', 'new.json', 'run.json', 'gate.json') if os.path.exists(h + '/work/' + f)]
check('failed gate: list and new exit 3, build refuses, no files left', r2.returncode == 3 and r3.returncode == 3 and r4.returncode != 0 and not left, 'codes %s %s %s left %s' % (r2.returncode, r3.returncode, r4.returncode, left))
# the user's case: complete state means nothing new and nothing to summarise
g = json.load(open(os.path.join(ROOT, 'tests', 'golden', 'listing.json')))
allkeys = [e for v in g['res'].values() for e in v['window']]
logged = '#FILE\t%s\n%s' % (F1, ''.join('%s\t%s\n' % (e[2] or '', e[1]) for v in g['res'].values() for e in v['window']))
F_BIG = 'cm-run-20261204T1842Z-n%d.json' % len(allkeys)
logged = logged.replace(F1, F_BIG, 1)
def full(prev):
    h = fresh(); write_state(h, [F_BIG], logged, prev)
    for a in ('fetch', 'list', 'new'): r = cm(h, a)
    out = r.stdout
    n = [l for l in out.splitlines() if l.startswith('NEW ')]
    return h, out, n
h, out, n = full(dict({'s%d' % int(k): v['hash'] for k, v in g['res'].items()}, files=[F_BIG]))
check('same hashes: all 9 sources skipped, NEW 0', 'SKIPPED_UNCHANGED_SOURCES [1, 2, 3, 4, 5, 6, 7, 8, 9]' in out and n == ['NEW 0'], out[-400:])
h, out, n = full(dict({'s%d' % i: 'f' * 16 for i in range(1, 8)}, files=[F_BIG]))
check('different hashes but every item logged: nothing new, nothing to summarise', n == ['NEW 0'], out[-400:])
# the full pipeline run writes a gated file name
r = cm(h, 'build', 'm')
check('build of a gated run writes the -g1 file name', r.returncode == 0 and 'FILENAME cm-run-20261205T1200Z-n0-g1.json' in r.stdout, r.stdout[:200] + r.stderr[-200:])
sys.exit(1 if bad[0] else 0)
