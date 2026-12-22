"""Source 9 (Boris Cherny's personal blog, feed only): listed from its Atom feed, story page fetched, date checked, tolerates a log without s9."""
import json, os, subprocess, sys, tempfile
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
FX = os.path.join(ROOT, 'tests', 'fixtures', 'boris_cherny')
URL = 'https://borischerny.com/ai/2026/12/21/software-singularity.html'
home = tempfile.mkdtemp(prefix='cm9-'); W = home + '/work/'; os.makedirs(W); os.makedirs(home + '/monitor')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pipeline
# the previous run file was written before this source existed: no s9 hash
prev = _pipeline.run_file(home, '20261221T0000Z', hashes={k: v for k, v in _pipeline.H.items() if k < 's9'})
env = dict(os.environ, CM_HOME=home, CM_NOW='2026-12-22T06:00:00Z', CM_OFFLINE='1', CM_FIXTURES=FX, CM_OUT=home)
def cm(*a):
    r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'cm.py')] + list(a), env=env, capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout + r.stderr
bad = 0
def check(name, ok, extra=''):
    global bad; bad += not ok; print('PASS' if ok else 'FAIL', name, '' if ok else extra)
rc, out = cm('state', prev); check('state accepts a previous run file with no s9', rc == 0 and 'STATE_OK' in out, out[-300:])
rc, out = cm('fetch'); check('fetch writes the feed as f9', rc == 0 and 'f9 http=200' in out, out[-300:])
rc, out = cm('list'); check('list passes the gate with no s9 hash', rc == 0 and 'STATE_INCOMPLETE' not in out, out[-400:])
check('S9 lists the 10 feed entries, only the Dec 21 post in the window', 'S9 Boris Cherny blog extracted=10 in_window=1 ' in out and URL in out, out[-600:])
rc, out = cm('new'); items = [e for e in json.load(open(W + 'new.json')) if e['sid'] == 9]
check('new: one story, verified on its page, date matches', rc == 0 and len(items) == 1 and items[0]['status'] == 'story' and items[0]['verified'] == 'page' and items[0]['date'] == items[0]['page_date'] == '2026-12-21' and len(items[0]['text']) > 500 and 'DATE_MISMATCH_DROPPED []' in out, out[-500:])
rc, out = cm('build', 'test-model'); run = json.load(open(W + 'run.json'))
check('build: source 9 is reported and hashed under its own name', rc == 0 and run['sources_checked'][8]['http'] == '200' and 's9' in run['health']['hashes'] and [i['source'] for i in run['items']] == ['Boris Cherny blog'], out[-400:])
sys.exit(1 if bad else 0)
