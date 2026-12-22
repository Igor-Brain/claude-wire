"""The log of known items: carried inside every run file, checked, merged, pruned, and fail-closed."""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pipeline
from _pipeline import run_file, cmod, ROOT, NOW, H
bad = [0]
def check(name, ok, detail=''): print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '  ' + str(detail)[:400])); bad[0] += not ok
def fresh(): h = tempfile.mkdtemp(prefix='cms-'); os.makedirs(h + '/work'); os.makedirs(h + '/monitor'); return h
def cm(home, *args, **kw):
    e = dict(os.environ, CM_HOME=home, CM_NOW=NOW, CM_OFFLINE='1', CM_OUT=home, **kw); e.pop('CM_FIXTURES', None)
    if not kw: e.pop('CM_STATE_OPTIONAL', None)
    return subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'cm.py')] + list(args), env=e, capture_output=True, text=True, timeout=300)
def it(n, date='2026-12-03', src='Claude changelog', title=None): return dict(url='https://x.test/%s#a_b' % n, title=title or 'Title "%s" [x] \\ y' % n, date=date, source=src)
def expect(name, code, word, *paths, home=None):
    h = home or fresh(); r = cm(h, 'state', *paths); check(name, r.returncode == code and word in r.stdout, (r.returncode, r.stdout, r.stderr[-300:])); return h
h = fresh(); A = run_file(h, '20261204T1842Z', [it(1), it(2)])
expect('a plain run file is accepted', 0, 'known_items=2', A)
E_ = run_file(h, '20261204T1842Z', [it(1), it(2)], escaped=True)
h1 = expect('a saved Drive read with quotes, brackets and backslashes gives the same log', 0, 'known_items=2', E_)
h2 = fresh(); cm(h2, 'state', A); check('plain and escaped agree', json.load(open(h1 + '/work/state.json'))['days'] == json.load(open(h2 + '/work/state.json'))['days'])
expect('no file fails', 3, 'no run file was given'); expect('missing file fails', 3, 'cannot be read', h + '/nope.txt')
p = h + '/junk.txt'; open(p, 'w').write('{"fileContent": "cut off'); expect('truncated result fails', 3, 'cannot be read', p)
expect('item count must match the name', 3, 'should hold 3 items', run_file(h, '20261204T0100Z', [it(1)], name='cm-run-20261204T0100Z-n3-g2.json'))
expect('newest file without a log fails', 3, 'carries no log', run_file(h, '20261204T0200Z', [it(1)], log=False))
expect('hashes must be valid', 3, 'no valid hash for s4', run_file(h, '20261204T0300Z', hashes=dict(H, s4='xyz')))
p = run_file(h, '20261204T0400Z', [it(1)]); t = open(p).read(); k = cmod.hk(it(1)['url']); open(p, 'w').write(t.replace(k, k[::-1])); expect('a changed log fails its checksum', 3, 'checksum', p)
B = run_file(h, '20261204T1940Z', [it(3)], log={'2026-12-03': [[cmod.hk('https://x.test/9'), cmod.hk('Nine')]]}); O = run_file(h, '20261203T1940Z', [it(5)], log=False)
hh = expect('newest log + its own items + the older file are merged, in any order', 0, 'known_items=3', O, B); check('newest is chosen by name, not by order', json.load(open(hh + '/work/state.json'))['files'][0] == os.path.basename(B))
expect('an old newest file only warns', 0, 'STATE_WARNING', run_file(h, '20261201T0000Z'))
# fail-closed: nothing can run on a missing log
h = fresh(); 
for f in ('listing.json', 'new.json', 'run.json'): open(h + '/work/' + f, 'w').write('{}')
r0 = cm(h, 'run'); left = [f for f in ('listing.json', 'new.json', 'run.json') if os.path.exists(h + '/work/' + f)]
rs = [cm(h, 'list').returncode, cm(h, 'new').returncode, cm(h, 'build', 'm').returncode]
check('without a log: run, list, new and build all stop, nothing is left behind', r0.returncode == 3 and 'http=' not in r0.stdout and rs == [3, 3, 3] and not left, (r0.returncode, rs, left))
check('the canary seam still lists without a log', cm(fresh(), 'fetch', CM_STATE_OPTIONAL='1').returncode == 0)
# a complete log means nothing new
g = json.load(open(os.path.join(ROOT, 'tests', 'golden', 'listing.json')))
allitems = [dict(date=e[0], title=e[1], url=e[2], source=cmod.SRC[int(n)][0]) for n, v in g['res'].items() for e in v['window']]
h = fresh(); r = cm(h, 'run', run_file(h, '20261204T1842Z', allitems, hashes={'s' + k: v['hash'] for k, v in g['res'].items()}))
check('same hashes: every source skipped, NEW 0', r.returncode == 0 and 'SKIPPED_UNCHANGED_SOURCES [1, 2, 3, 4, 5, 6, 7, 8, 9]' in r.stdout and '\nNEW 0\n' in r.stdout, r.stdout[-400:] + r.stderr[-300:])
h = fresh(); r = cm(h, 'run', run_file(h, '20261204T1842Z', allitems)); check('new hashes but every item known: NEW 0', '\nNEW 0\n' in r.stdout, r.stdout[-400:])
check('run prints counts, not the whole listing', ' | feed' not in r.stdout and len(r.stdout) < 3500, len(r.stdout))
# chain: what one run writes, the next one reads
h = fresh(); r = cm(h, 'run', run_file(h, '20261204T0000Z', [it(7, '2026-11-20'), it(8)])); n1 = int(r.stdout.split('\nNEW ')[1].split('\n')[0]); open(h + '/work/t0', 'w').write('1796470000'); r = cm(h, 'build', 'm')
rf = [f for f in os.listdir(h) if f.startswith('cm-run-20261205T1200Z')][0]; j = json.load(open(h + '/' + rf)); bf = json.load(open(h + '/cm-budget-20261205T1200Z-cunknown.json'))
check('build writes a -g2 run file and a budget file, and prints upload references, not content', rf == 'cm-run-20261205T1200Z-n%d-g2.json' % n1 and 'RUN_CONTENT sha256:' in r.stdout and 'BUDGET_CONTENT sha256:' in r.stdout and len(r.stdout) < 900 and bf['drive_calls'] == 4 and isinstance(bf['wall_time_s'], int), r.stdout + str(bf))
check('items older than the log window are pruned, recent ones kept', '2026-11-20' not in j['log']['days'] and cmod.hk(it(8)['url']) in json.dumps(j['log']['days']))
h3 = fresh(); r = cm(h3, 'run', h + '/' + rf); check('the next run on that file alone finds nothing new', n1 > 5 and '\nNEW 0\n' in r.stdout, (n1, r.stdout[-300:]))
# incidents share titles
a, b = it('inc1', src='Claude status', title='Elevated errors'), dict(it('inc2', src='Claude status', title='Elevated errors'), sid=7)
ks = {x[0] for v in cmod.item_rows([a]).values() for x in v}; ts = {x[1] for v in cmod.item_rows([a]).values() for x in v} - {''}
check('a second incident with the same title is still new', not cmod.seen(b, ks, ts) and cmod.seen(dict(a, sid=7), ks, ts))
sys.exit(1 if bad[0] else 0)
