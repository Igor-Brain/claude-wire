"""Story choice: duplicates collapse, important items come first, 'Action needed' is precise, product labels are clean."""
import importlib.util, os, sys
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cm.py')
sp = importlib.util.spec_from_file_location('cm', p); cm = importlib.util.module_from_spec(sp); sp.loader.exec_module(cm)
bad = 0
def check(name, ok, extra=''):
    global bad; bad += not ok; print('PASS' if ok else 'FAIL', name, '' if ok else extra)
def e(src, title, tags=(), date='2026-12-21', url=None): return dict(source=src, title=title, date=date, url=url or 'https://x/' + title.replace(' ', '-'), tags=[list(t) for t in tags])
REL, ACT = ('Release signal', 'Model release', 'mentioned'), ('Action', 'Action needed', 'mentioned')
u = cm.uniq([e('b', 'A', url='https://x/a'), e('b', 'A', url='https://x/a/'), e('b', 'B')]); check('uniq keeps one entry per URL', [x['title'] for x in u] == ['A', 'B'], u)
u = cm.uniq([dict(e('b', 'A'), url=None), dict(e('b', 'A'), url=None), dict(e('b', 'C'), url=None)]); check('uniq without URLs uses date and title', len(u) == 2, u)
L = [e('Claude blog', 'Zebra story'), e('Claude Platform release notes', 'Claude Opus 5.6', [REL]), e('Anthropic news', 'Introducing Claude Opus 5.6 and Claude Sonnet 5.6', [REL]),
     e('Claude changelog', 'Thinking is always on', [ACT]), e('Anthropic news', 'Constitution'), e('Claude Platform release notes', 'Claude Haiku 6', [REL])]
o = [x['title'] for x in cm.order_by_rank(L)]
check('the launch comes first, whatever its title starts with', o[0].startswith('Introducing'), o)
check('a release of another model still ranks above action items', o.index('Claude Haiku 6') < o.index('Thinking is always on'), o)
check('a note repeating a covered release drops below ordinary news', o.index('Claude Opus 5.6') > o.index('Constitution'), o)
check('blog articles come last', o[-1] == 'Zebra story', o)
check('order does not depend on input order', o == [x['title'] for x in cm.order_by_rank(L[::-1])])
C, P = 'Claude changelog', 'Claude Platform release notes'
for want, src, title, text in [
    (1, C, 'Thinking is always on in Claude Sonnet 5.6', ''), (1, C, 'Auto mode changes on February 16, 2027', ''), (1, P, 'TLS certificates are changing to P-384 keys', ''),
    (1, P, 'Structured outputs', 'Before you switch models, handle this stop reason'), (1, P, 'X', 'Requests that set it return a 400 error'), (1, P, 'X', 'You must migrate before May'),
    (1, P, 'Claude API calls from limited sandboxes', 'The Claude API has started to reject more calls'), (0, P, 'Rust SDK', 'Until version 1.0, minor releases can include breaking changes.'), (0, C, 'Project tags is now generally available', 'Tag your projects.'),
    (0, C, 'More voice languages', 'Voice now works in more languages.'), (0, 'Claude blog', 'Why teams no longer write tests', 'breaking changes'), (0, 'Claude Code changelog', '2.1.354', 'Fixed a bug: no longer works')]:
    check('action=%d: %s / %s' % (want, title, text[:40]), cm.needs_action(src, title, text) == bool(want))
check('stage deprecated is always action needed', cm.needs_action(C, 'Old thing', '', 'deprecated'))
def prod(t): return [x[1] for x in cm.tag_item('Claude blog', 'T', t) if x[0] == 'Product']
check('product label stops before the author', prod('Category Security Product Claude Enterprise Author Michael Moore Date December 18, 2026 Body') == ['Claude Enterprise'], prod('Category Security Product Claude Enterprise Author Michael Moore Date December 18, 2026 Body'))
check('several products still split', prod('Product Claude Code, Claude apps Date December 1, 2026 Body') == ['Claude Code', 'Claude apps'])
sys.exit(1 if bad else 0)
