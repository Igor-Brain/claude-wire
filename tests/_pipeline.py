"""Run cm.py offline on the saved fixtures with a frozen clock and return normalised outputs."""
import hashlib, json, os, subprocess, sys, tempfile
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
NOW = '2026-12-05T12:00:00Z'

MIN_FILE = 'cm-run-20261204T0000Z-n0.json'
def write_state(home, files=(MIN_FILE,), logged='#FILE\t' + MIN_FILE + '\n', prev=None):
    """Write what STEP 1 writes: files.txt, logged.txt, prev.json (None = valid minimal hashes that match nothing)."""
    W = home + '/work/'
    if files is not None: open(W + 'files.txt', 'w').write('\n'.join(files) + ('\n' if files else ''))
    if logged is not None: open(W + 'logged.txt', 'w').write(logged)
    if prev is None: prev = dict({'s%d' % i: '0' * 16 for i in range(1, 8)}, files=list(files or []))
    if prev is not False: open(W + 'prev.json', 'w').write(json.dumps(prev))

def run(home=None, state=True):
    home = home or tempfile.mkdtemp(prefix='cmw-')
    os.makedirs(home + '/work', exist_ok=True); os.makedirs(home + '/monitor', exist_ok=True)
    if state: write_state(home)
    env = dict(os.environ, CM_HOME=home, CM_NOW=NOW, CM_OFFLINE='1')
    env.pop('CM_FIXTURES', None)
    for args in (['fetch'], ['list'], ['new'], ['build', 'test-model']):
        r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'cm.py')] + args, env=env, capture_output=True, text=True, timeout=300)
        if r.returncode != 0: raise SystemExit('cm.py %s failed:\n%s' % (args[0], r.stderr[-2000:]))
    W = home + '/work/'
    L = json.load(open(W + 'listing.json'))
    listing = dict(today=L['today'], problems=L['problems'], sitemap=L['sitemap'], recon=L['recon'],
                   res={k: dict(all=v['all'], hash=v['hash'], window=[[e['date'], e['title'], e['url'], e['origin']] for e in v['window']]) for k, v in sorted(L['res'].items())})
    new = [dict(id=e['id'], source=e['source'], date=e['date'], title=e['title'], url=e['url'], status=e['status'], verified=e['verified'],
                text_len=len(e.get('text') or ''), text_sha=hashlib.sha1((e.get('text') or '').encode()).hexdigest()[:12], tags=e['tags']) for e in json.load(open(W + 'new.json'))]
    return dict(listing=listing, new=new, run=json.load(open(W + 'run.json')))
