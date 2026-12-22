"""Run cm.py offline on the saved fixtures with a frozen clock and return normalised outputs."""
import hashlib, json, os, re, subprocess, sys, tempfile
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
NOW = '2026-12-05T12:00:00Z'

import importlib.util
_sp = importlib.util.spec_from_file_location('cm', os.path.join(ROOT, 'cm.py')); cmod = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(cmod)
H = {'s%d' % i: '%016x' % (i * 977) for i in range(1, 10)}
def run_file(d, ts='20261204T0000Z', items=(), log=None, hashes=None, name=None, escaped=False):
    """Write a run file the way the monitor finds it: plain, or as a saved Drive read (JSON with markdown-escaped fileContent)."""
    items = [dict(i) for i in items]; days = cmod.item_rows(items) if log is None else log
    j = dict(run_at='2026-12-04T00:00:00Z', items=items, health=dict(hashes=H if hashes is None else hashes))
    if log is not False: j['log'] = dict(v=1, days=days, sum=cmod.log_sum(days))
    name = name or 'cm-run-%s-n%d-g2.json' % (ts, len(items)); t = json.dumps(j, ensure_ascii=False)
    if escaped: t = json.dumps(dict(fileContent=re.sub(r'([\\\\_\[\]*#<>!()])', r'\\\1', t), title=name))
    p = os.path.join(d, 'saved-%s.txt' % ts if escaped else name); open(p, 'w', encoding='utf-8').write(t); return p

def run(home=None):
    home = home or tempfile.mkdtemp(prefix='cmw-')
    os.makedirs(home + '/work', exist_ok=True); os.makedirs(home + '/monitor', exist_ok=True)
    env = dict(os.environ, CM_HOME=home, CM_NOW=NOW, CM_OFFLINE='1', CM_OUT=home)
    env.pop('CM_FIXTURES', None)
    for args in (['state', run_file(home)], ['fetch'], ['list'], ['new'], ['build', 'test-model']):
        r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'cm.py')] + args, env=env, capture_output=True, text=True, timeout=300)
        if r.returncode != 0: raise SystemExit('cm.py %s failed:\n%s' % (args[0], r.stderr[-2000:]))
    W = home + '/work/'
    L = json.load(open(W + 'listing.json'))
    listing = dict(today=L['today'], problems=L['problems'], sitemap=L['sitemap'], recon=L['recon'],
                   res={k: dict(all=v['all'], hash=v['hash'], window=[[e['date'], e['title'], e['url'], e['origin']] for e in v['window']]) for k, v in sorted(L['res'].items())})
    new = [dict(id=e['id'], source=e['source'], date=e['date'], title=e['title'], url=e['url'], status=e['status'], verified=e['verified'],
                text_len=len(e.get('text') or ''), text_sha=hashlib.sha1((e.get('text') or '').encode()).hexdigest()[:12], tags=e['tags']) for e in json.load(open(W + 'new.json'))]
    return dict(listing=listing, new=new, run=json.load(open(W + 'run.json')))
