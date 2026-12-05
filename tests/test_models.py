import importlib.util, os, sys
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cm.py')
sp = importlib.util.spec_from_file_location('cm', p); cm = importlib.util.module_from_spec(sp); sp.loader.exec_module(cm)
POS = [('Claude Opus 5.5 is available', ['Opus'], ['Opus 5.5']), ('Claude 3.5 Sonnet', ['Sonnet'], ['Sonnet 3.5']),
       ('use claude-opus-4-5-20251101 here', ['Opus'], ['Opus 4.5']), ('claude-3-5-sonnet-20241022', ['Sonnet'], ['Sonnet 3.5']),
       ('Haiku 4.5s are fast', ['Haiku'], ['Haiku 4.5']), ('Mythos Preview access', ['Mythos'], ['Mythos Preview']),
       ('the Claude Opus models and Sonnet models', ['Opus', 'Sonnet'], [])]
NEG = ['opus alias in config', 'He wrote a haiku about spring', 'an old fable of the fox', 'the mythos of the hero',
       'Sonnet 01 section', 'Opus 5 percent', 'a sonnet by Shakespeare', 'Fable is a word', 'Haiku Haiku']
bad = 0
for t, f, v in POS:
    gf, gv = cm.body_models(t)
    ok = sorted(gf) == sorted(f) and sorted(gv) == sorted(v); bad += not ok; print('PASS' if ok else 'FAIL', t, sorted(gf), sorted(gv))
for t in NEG:
    gf, gv = cm.body_models(t)
    ok = not gf and not gv; bad += not ok; print('PASS' if ok else 'FAIL', 'neg:', t)
sys.exit(1 if bad else 0)
