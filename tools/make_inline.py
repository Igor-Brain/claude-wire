"""Generate the seam-free copy of cm.py that the scheduled prompt can carry as its offline fallback.
Usage: python3 tools/make_inline.py [--root DIR] [--now ISO]   (--root and --now are for tests only)"""
import os, re, sys
here = os.path.dirname(os.path.abspath(__file__))
def make(src, root='/tmp', now=None):
    s = src
    def sub(old, new, count=1):
        nonlocal s
        assert s.count(old) == count, (old[:60], s.count(old))
        s = s.replace(old, new)
    sub("BASE = os.environ.get('CM_HOME') or '/tmp'  # test seam: where fetched pages and work files live\nMDIR = BASE + '/monitor'\n", '')
    a = s.index('def utcnow():'); b = s.index('def clean(s):'); s = s[:a] + s[b:]
    clock = "datetime.datetime.fromisoformat('%s')" % now.replace('Z', '+00:00') if now else 'datetime.datetime.now(datetime.timezone.utc)'
    s = s.replace('utcnow()', clock)
    s = s.replace("MDIR + '/", "'%s/monitor/' + '" % root).replace("os.makedirs(MDIR, exist_ok=True)", "os.makedirs('%s/monitor', exist_ok=True)" % root)
    sub("W = BASE + '/work/'", "W = '%s/work/'" % root)
    a = s.index("    if os.environ.get('CM_OFFLINE'):"); b = s.index('    r = subprocess.run(', a); s = s[:a] + s[b:]
    sub("STATE_OPTIONAL = bool(os.environ.get('CM_STATE_OPTIONAL'))  # test seam: skip the log-completeness gate", 'STATE_OPTIONAL = False')
    assert 'CM_' not in s and 'MDIR' not in s and 'BASE' not in s, 'a seam is left'
    return s
if __name__ == '__main__':
    root = sys.argv[sys.argv.index('--root') + 1] if '--root' in sys.argv else '/tmp'
    now = sys.argv[sys.argv.index('--now') + 1] if '--now' in sys.argv else None
    sys.stdout.write(make(open(os.path.join(here, '..', 'cm.py'), encoding='utf-8').read(), root, now))
