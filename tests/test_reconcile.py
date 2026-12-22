"""reconcile(): a page-only entry newer than the feed's newest entry is feed lag, not a disagreement."""
import importlib.util, os, sys
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cm.py')
sp = importlib.util.spec_from_file_location('cm', p); cm = importlib.util.module_from_spec(sp); sp.loader.exec_module(cm)
def e(d, t): return dict(date=d, title=t, url='https://x/' + t, text='', origin='t')
LO, TODAY = '2026-12-01', '2026-12-08'
def rec(page, feed, n=5): return cm.reconcile(n, page, feed, LO, TODAY)[1]
cases = [
 ('feed lags the page: newer page-only entries are feed_lag', [e('2026-12-08', 'a'), e('2026-12-03', 'b')], [e('2026-12-03', 'b')], [], [], ['a']),
 ('page-only entry older than the feed newest is a real disagreement', [e('2026-12-03', 'b'), e('2026-12-02', 'c')], [e('2026-12-05', 'z'), e('2026-12-03', 'b')], ['c'], ['z'], []),
 ('same date as the feed newest is not lag', [e('2026-12-05', 'p'), e('2026-12-05', 'q')], [e('2026-12-05', 'q')], ['p'], [], []),
 ('feed-only entry is always a disagreement', [e('2026-12-03', 'b')], [e('2026-12-03', 'b'), e('2026-12-04', 'f')], [], ['f'], []),
 ('empty feed: nothing is called lag', [e('2026-12-08', 'a')], [], ['a'], [], []),
 ('both agree', [e('2026-12-03', 'b')], [e('2026-12-03', 'b')], [], [], []),
]
bad = 0
for name, page, feed, oh, of, fl in cases:
    r = rec(page, feed); ok = r['only_html'] == oh and r['only_feed'] == of and r['feed_lag'] == fl
    bad += not ok; print('PASS' if ok else 'FAIL', name, '' if ok else r)
def check(name, ok, extra=''):
    global bad; bad += not ok; print('PASS' if ok else 'FAIL', name, '' if ok else extra)
b, f, g = e('2026-12-03', 'b'), e('2026-12-04', 'f'), e('2026-12-04', 'g')
r = rec([b], [b, f], 4); check('blog page leaves out an article its feed has: page_omits, not a disagreement', r['only_feed'] == [] and r['page_omits'] == ['f'], r)
r = rec([b], [b, f, g], 4); check('blog page shows under half of what the feed has: still a disagreement', r['only_feed'] == ['f', 'g'] and r['page_omits'] == [], r)
r = rec([], [f], 4); check('blog page shows nothing: still a disagreement', r['only_feed'] == ['f'], r)
sys.exit(1 if bad else 0)
