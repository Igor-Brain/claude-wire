"""Source 8 (claude.dev blog, feed only): listed from its RSS, story page fetched, date checked, gate tolerates a prev.json without s8."""
import json, os, subprocess, sys, tempfile
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
FX = os.path.join(ROOT, 'tests', 'fixtures', 'claude_dev')
home = tempfile.mkdtemp(prefix='cm8-'); W = home + '/work/'; os.makedirs(W); os.makedirs(home + '/monitor')
MIN = 'cm-run-20261208T0000Z-n0-g1.json'
open(W + 'files.txt', 'w').write(MIN + '\n'); open(W + 'logged.txt', 'w').write('#FILE\t' + MIN + '\n')
# prev.json as written before claude.dev existed: hashes s1..s7 only
open(W + 'prev.json', 'w').write(json.dumps(dict({'s%d' % i: '0' * 16 for i in range(1, 8)}, files=[MIN])))
env = dict(os.environ, CM_HOME=home, CM_NOW='2026-12-08T20:00:00Z', CM_OFFLINE='1', CM_FIXTURES=FX)
def cm(*a):
    r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'cm.py')] + list(a), env=env, capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout + r.stderr
bad = 0
def check(name, ok, extra=''):
    global bad; bad += not ok; print('PASS' if ok else 'FAIL', name, '' if ok else extra)
rc, out = cm('fetch'); check('fetch writes the feed as f8', rc == 0 and os.path.exists(home + '/monitor/f8.xml') and 'f8 http=200' in out, out[-300:])
rc, out = cm('list'); check('list passes the gate with no s8 in prev.json', rc == 0 and 'STATE_INCOMPLETE' not in out, out[-400:])
check('S8 lists the 23 feed entries, 2 in the window', 'S8 claude.dev blog extracted=23 in_window=2 ' in out, out[-600:])
check('both Dec 8 posts are listed with their URLs', '8 | 2026-12-08 | Unhobbling agent harnesses | https://claude.dev/blog/unhobbling-agent-harnesses | feed' in out and 'our-prs-doubled-every-45-days | feed' in out, out[-800:])
rc, out = cm('new'); items = [e for e in json.load(open(W + 'new.json')) if e['sid'] == 8]
check('new: both items are stories verified on the page, none dropped for a date mismatch', rc == 0 and len(items) == 2 and all(e['status'] == 'story' and e['verified'] == 'page' and len(e['text']) > 200 for e in items) and 'DATE_MISMATCH_DROPPED []' in out, out[-500:])
rc, out = cm('build', 'test-model'); run = json.load(open(W + 'run.json'))
check('build: sources_checked lists every source, id 8 is claude.dev with its feed status', rc == 0 and [s['id'] for s in run['sources_checked']] == list(range(1, 10)) and run['sources_checked'][7]['http'] == '200' and run['sources_checked'][7]['url'] == 'https://claude.dev/blog', out[-400:])
check('build: hashes include s8, source 8 is fetched and raises no problem (the other sources have no fixtures here)', 's8' in run['health']['hashes'] and run['health']['fetched'] == 1 and not [x for x in run['health']['problems'] if 'source 8' in x or 'feed 8' in x], json.dumps(run['health'])[:400])
check('build: items carry the claude.dev blog source name', {i['source'] for i in run['items'] if 'claude.dev' in (i['url'] or '')} == {'claude.dev blog'})
# a prev.json carrying a malformed s8 must still fail closed
open(W + 'prev.json', 'w').write(json.dumps(dict({'s%d' % i: '0' * 16 for i in range(1, 9)}, files=[MIN], s8='zz')))
rc, out = cm('gate'); check('gate rejects a malformed s8 hash', rc == 3 and 's8' in out, out[-300:])
sys.exit(1 if bad else 0)
