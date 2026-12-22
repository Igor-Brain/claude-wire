import re, sys, json, html, hashlib, datetime, subprocess, os
import xml.etree.ElementTree as ET
import urllib.parse
from email.utils import parsedate_to_datetime
MON = {m: i + 1 for i, m in enumerate(['jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec'])}
SRC = {
 1: ('Claude changelog', 'https://claude.com/changelog', 'https://claude.com'),
 2: ('Anthropic news', 'https://www.anthropic.com/news', 'https://www.anthropic.com'),
 3: ('Anthropic research', 'https://www.anthropic.com/research', 'https://www.anthropic.com'),
 4: ('Claude blog', 'https://claude.com/blog', 'https://claude.com'),
 5: ('Claude Code changelog', 'https://code.claude.com/docs/en/changelog', 'https://code.claude.com/docs/en/changelog'),
 6: ('Claude Platform release notes', 'https://platform.claude.com/docs/en/release-notes/overview', 'https://platform.claude.com/docs/en/release-notes/overview'),
 7: ('Claude status', 'https://status.claude.com/history', 'https://status.claude.com'),
 8: ('claude.dev blog', 'https://claude.dev/blog', 'https://claude.dev'),
 9: ('Boris Cherny blog', 'https://borischerny.com', 'https://borischerny.com'),  # personal blog of Claude Code's creator, not an official Anthropic page
}
FEED = {4: 'https://claude.com/resources/articles/rss.xml', 5: 'https://code.claude.com/docs/en/changelog/rss.xml', 6: 'https://platform.claude.com/docs/en/release-notes/feed.xml', 7: 'https://status.claude.com/history.atom', 8: 'https://claude.dev/rss.xml', 9: 'https://borischerny.com/feed.xml'}
FEEDONLY = (7, 8, 9)  # sources read from their feed alone (no page parser); the http key of their status is 'f<n>'
SID = range(1, 10)
STORY_PAGE = (1, 2, 3, 4, 8, 9)  # sources whose item page is fetched for the story text and the date check
NS = {'a': 'http://www.w3.org/2005/Atom', 'c': 'http://purl.org/rss/1.0/modules/content/'}
SITEMAP = 'https://www.anthropic.com/sitemap.xml'
BASE = os.environ.get('CM_HOME') or '/tmp'  # test seam: where fetched pages and work files live
MDIR = BASE + '/monitor'
def utcnow():  # test seam: CM_NOW=2026-12-05T12:00:00Z freezes the clock
    v = os.environ.get('CM_NOW')
    return datetime.datetime.fromisoformat(v.replace('Z', '+00:00')) if v else datetime.datetime.now(datetime.timezone.utc)
def clean(s):
    s = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', s, flags=re.S | re.I)
    s = re.sub(r'<[^>]+>', ' ', s)
    return re.sub(r'\s+', ' ', html.unescape(s)).strip()
def pdate(s):
    s = clean(s)
    m = re.search(r'([A-Za-z]{3})[a-z]*\.? (\d{1,2}), (\d{4})', s)
    if not m or m.group(1).lower() not in MON: return None
    try: return datetime.date(int(m.group(3)), MON[m.group(1).lower()], int(m.group(2))).isoformat()
    except ValueError: return None
def absu(base, href):
    if href.startswith('http'): return href.split('?')[0].rstrip('/')
    if href.startswith('#'): return base + href
    return (base + href).split('?')[0].rstrip('/')
def rd(n): return open(MDIR + '/s%d.html' % n, encoding='utf-8', errors='ignore').read()
def jd(t):
    try: return json.loads('"' + t + '"')
    except Exception: return t
def p1():
    h, out = rd(1), []
    for blk in h.split('data-post=""')[1:]:
        blk = blk[:6000]
        d = re.search(r'postDate[^>]*>([^<]+)<', blk); a = re.search(r'<h2[^>]*>\s*<a href="([^"]+)"[^>]*>(.*?)</a>', blk, re.S)
        s = re.search(r'summary[^>]*>(.*?)</div>', blk, re.S); sg = re.search(r'href="/changelog\?stage=([a-z]+)"', blk)
        if d and a: out.append(dict(date=pdate(d.group(1)), title=clean(a.group(2)), url=absu('https://claude.com', a.group(1)), text=clean(s.group(1)) if s else '', origin='entry block', stage=sg.group(1) if sg else None))
    return out
def ptime(n, base):
    h, out, seen = rd(n), [], set()
    for t in re.finditer(r'<time[^>]*>([^<]+)</time>', h):
        nxt = h.find('<time', t.end()); seg = h[t.end(): min(t.end() + 9000, nxt if nxt > 0 else len(h))]
        e = None; cands = []
        for a in re.finditer(r'<a [^>]*href="(/[^"]+)"[^>]*>', seg):
            inner = seg[a.end(): seg.find('</a>', a.end())]
            hd = re.search(r'<h[1-6][^>]*>(.*?)</h[1-6]>', inner, re.S)
            if hd: cands.append((a.start(), a.group(1), hd.group(1)))
        for m in re.finditer(r'<h[1-6][^>]*>\s*<a [^>]*href="(/[^"]+)"[^>]*>(.*?)</a>', seg, re.S):
            cands.append((m.start(), m.group(1), m.group(2)))
        if cands:
            c = sorted(cands)[0]; e = dict(date=pdate(t.group(1)), title=clean(c[2]), url=absu(base, c[1]), text='', origin='entry block')
        if not e: continue
        k = (e['url'], e['date'])
        if k not in seen: seen.add(k); out.append(e)
    return out
def emb(n, base, prefix):
    h = rd(n).replace('\\"', '"').replace('\\u0026', '&')
    out, seen = [], set()
    for m in re.finditer(r'"href":"(/[^"]+)","title":"([^"]+)"[^{}]{0,300}?"date":"([A-Za-z]{3}[a-z]*\.? \d{1,2}, \d{4})"', h):
        if not m.group(1).startswith(prefix): continue
        u = absu(base, m.group(1)); d = pdate(m.group(3))
        if not d or (u, d) in seen: continue
        seen.add((u, d)); out.append(dict(date=d, title=clean(jd(m.group(2))), url=u, text='', origin='embedded data'))
    return out
def merge(a, b):
    seen = set(e['url'] for e in a); out = list(a)
    for e in b:
        if e['url'] not in seen: seen.add(e['url']); out.append(e)
    return out
def p4():
    h, out = rd(4), []
    for m in re.finditer(r'<a href="(/[^"]+)" class="[^"]*ResourceCard[^"]*card[^"]*"[^>]*>', h):
        seg = h[m.end(): h.find('</a>', m.end())]
        d = re.search(r'__meta">([^<]+)<', seg); t = re.search(r'<h[1-6][^>]*>(.*?)</h[1-6]>', seg, re.S)
        if d and t: out.append(dict(date=pdate(d.group(1)), title=clean(t.group(1)), url=absu('https://claude.com', m.group(1)), text='', origin='entry block'))
    return out
def p5():
    h, out = rd(5), []
    for blk in h.split('<div class="update ')[1:]:
        blk = blk[:60000]
        i = re.search(r'id="([^"]+)"', blk); l = re.search(r'update-label">([^<]+)<', blk); d = re.search(r'update-description">([^<]+)<', blk)
        c = re.search(r'update-content">(.*)', blk, re.S)
        if i and l and d: out.append(dict(date=pdate(d.group(1)), title=clean(l.group(1)), url=SRC[5][2] + '#' + i.group(1), text=clean(c.group(1))[:3000] if c else '', origin='entry heading'))
    return out
def p6():
    h, out = rd(6), []
    parts = re.split(r'(<h3 id="[^"]+"[^>]*>[^<]+</h3>)', h)
    for k in range(1, len(parts) - 1, 2):
        d = pdate(parts[k])
        if not d: continue
        body = parts[k + 1]; ul = body.find('</ul>'); body = body[:ul if ul > 0 else 20000]
        for li in re.finditer(r'<li ([^>]*)>(.*?)</li>', body, re.S):
            attrs = li.group(1); nt = re.search(r'data-note-title="([^"]*)"', attrs); i = re.search(r'\bid="([^"]+)"', attrs)
            if not nt: continue
            out.append(dict(date=d, title=clean(nt.group(1)), url=SRC[6][2] + '#' + i.group(1) if i else None, text=clean(li.group(2))[:3000], origin='entry heading'))
    return out
def feed(n):
    try:
        r = ET.parse(MDIR + '/f%d.xml' % n).getroot(); out = []
        if r.tag.endswith('feed'):
            for e in r.findall('a:entry', NS):
                d = (e.findtext('a:published', namespaces=NS) or '')[:10]; l = e.find('a:link', NS)
                out.append(dict(date=d, title=clean(e.findtext('a:title', namespaces=NS) or ''), url=absu('', l.get('href')) if l is not None else None, text=clean(e.findtext('a:content', namespaces=NS) or '')[:3000], origin='feed'))
        else:
            for it in r.iter('item'):
                try: d = parsedate_to_datetime((it.findtext('pubDate') or '').strip()).astimezone(datetime.timezone.utc).date().isoformat()
                except Exception: continue
                body = clean(it.findtext('{%s}encoded' % NS['c']) or it.findtext('description') or '')[:3000]
                t = clean(it.findtext('title') or ''); u = (it.findtext('link') or '').strip().split('?')[0].rstrip('/')
                if n == 6: t = body[:90].rsplit(' ', 1)[0] if len(body) > 90 else body
                out.append(dict(date=d, title=t, url=u or None, text=body if n in (5, 6) else '', origin='feed'))
        return [e for e in out if e['date'] and re.match(r'^\d{4}-\d\d-\d\d$', e['date'])]
    except Exception as ex:
        print('FEED_PARSE_ERROR', n, ex); return None
def uniq(ents):
    """One entry per URL (entries without a URL: per date and title), first one wins. The Claude blog page prints some cards two or three times."""
    seen, out = set(), []
    for e in ents:
        k = norm(e['url']).rstrip('/') if e['url'] else (e['date'], norm(e['title']))
        if k not in seen: seen.add(k); out.append(e)
    return out
def reconcile(n, html_ents, feed_ents, lo, today):
    hu = set(e['url'] for e in html_ents if e['url']); fu = set(e['url'] for e in feed_ents if e['url'])
    inw = lambda e: lo <= e['date'] <= today
    only_html = [e for e in html_ents if inw(e) and e['url'] not in fu]; only_feed = [e for e in feed_ents if inw(e) and e['url'] not in hu]
    fmax = max([e['date'] for e in feed_ents], default=None)  # a page-only entry newer than the feed's newest entry is feed lag, not a disagreement
    feed_lag = [e for e in only_html if fmax and e['date'] > fmax]; only_html = [e for e in only_html if e not in feed_lag]
    page_omits, seen_on_page = [], sum(1 for e in html_ents if inw(e))
    # The blog page is a curated selection: it never shows every article its feed has. That is expected while the page still shows at least half as many as the feed.
    if n == 4 and seen_on_page and seen_on_page * 2 >= sum(1 for e in feed_ents if inw(e)): page_omits, only_feed = only_feed, []
    by = dict((e['url'], e) for e in html_ents if e['url']); out = list(html_ents)
    for e in feed_ents:
        if e['url'] in by:
            if not by[e['url']].get('text') and e.get('text'): by[e['url']]['text'] = e['text']
        else: out.append(e)
    return out, dict(html_total=len(html_ents), html=sum(1 for e in html_ents if inw(e)), feed=sum(1 for e in feed_ents if inw(e)), only_html=[e['title'][:60] for e in only_html], only_feed=[e['title'][:60] for e in only_feed], feed_lag=[e['title'][:60] for e in feed_lag], page_omits=[e['title'][:60] for e in page_omits])
def build(today):
    res = {}
    P = {1: p1, 2: lambda: merge(ptime(2, 'https://www.anthropic.com'), emb(2, 'https://www.anthropic.com', '/news/')), 3: lambda: merge(ptime(3, 'https://www.anthropic.com'), emb(3, 'https://www.anthropic.com', '/research/')), 4: p4, 5: p5, 6: p6}
    lo = (today - datetime.timedelta(days=7)).isoformat(); recon = {}; feedfail = []
    for n in SID:
        try: ents = uniq([e for e in P[n]() if e['date']]) if n in P else []
        except Exception as ex: ents = []; print('PARSE_ERROR', n, ex)
        if n in FEED:
            fe = feed(n)
            if fe is None or not fe: feedfail.append(n); fe = []
            fe = uniq(fe)
            if n in FEEDONLY: ents = fe
            else: ents, recon[str(n)] = reconcile(n, ents, fe, lo, today.isoformat())
        for e in ents: e['source'] = SRC[n][0]; e['sid'] = n
        top = sorted(ents, key=lambda e: (e['date'], e['title']), reverse=True)[:30]
        hs = hashlib.sha256('\n'.join(sorted('%s|%s|%s' % (e['date'], e['title'], e['url']) for e in top)).encode()).hexdigest()[:16]
        res[n] = dict(all=len(ents), hash=hs, window=[e for e in ents if lo <= e['date'] <= today.isoformat()])
    RECON.update(recon); FEEDFAIL.extend(feedfail)
    return res
def fetch(url, limit):
    if os.environ.get('CM_OFFLINE'):  # test seam: serve saved pages from tests/fixtures/web/<sha1(url)>.gz, 404 otherwise
        import gzip
        d = os.environ.get('CM_FIXTURES') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'fixtures', 'web')
        p = os.path.join(d, hashlib.sha1(url.encode()).hexdigest() + '.gz')
        if os.path.exists(p): return '200', gzip.open(p).read().decode('utf-8', 'ignore')[:limit]
        return '404', ''
    r = subprocess.run(['curl', '-sL', '-m', '25', '-A', 'Mozilla/5.0', '-w', '\n%{http_code}', url], capture_output=True)
    b = r.stdout; i = b.rfind(b'\n'); code = b[i + 1:].decode() if i >= 0 else '0'
    return code, b[:i][:limit].decode('utf-8', 'ignore')
RAWP = {}
def item(url):
    code, out = fetch(url, 600000); RAWP[url] = out
    pub = None
    for pat in (r'article:published_time" content="([^"]+)"', r'"datePublished":\s*"([^"]+)"', r'<time[^>]*datetime="([^"]+)"'):
        m = re.search(pat, out)
        if m: pub = m.group(1)[:10]; break
    if not pub:
        m = re.search(r'<time[^>]*>([^<]+)</time>', out)
        pub = pdate(m.group(1)) if m else None
    body = re.search(r'<main.*?</main>', out, re.S) or re.search(r'<article.*?</article>', out, re.S)
    txt = clean(body.group(0)) if body else clean(out)
    if not pub: pub = pdate(txt[:300])
    tm = re.search(r'<meta property="og:title" content="([^"]+)"', out) or re.search(r'<title>([^<]+)</title>', out)
    title = clean(tm.group(1)) if tm else ''
    return code, pub, txt, title
FAM = ['Fable', 'Mythos', 'Opus', 'Sonnet', 'Haiku']
RESEARCH_AREAS = ['Alignment', 'Economics', 'Engineering', 'Frontier Red Team', 'Interpretability', 'Societal Impacts', 'Science']
STAGE = {'beta': 'Beta', 'ga': 'Generally available', 'deprecated': 'Deprecated'}
SURF_MAP = {'mobile': 'Mobile app', 'desktop': 'Desktop app', 'cli': 'CLI', 'web': 'Web', 'ide': 'IDE', 'chrome': 'Claude in Chrome',
            'slack': 'Slack', 'claude-for-microsoft-365': 'Microsoft 365', 'claude-for-google-workspace': 'Google Workspace', 'console': 'Console'}
def _txt(s): return html.unescape(re.sub(r'<[^>]+>', '', s)).strip()
def body_of(text):
    t = re.sub(r'Related articles.*?View more', ' ', text, flags=re.S)
    return re.split(r'Earlier updates', t)[0]
def changelog_labels(raw):
    """Deterministic: the <dl ...meta> taxonomy block printed on a claude.com/changelog entry page."""
    m = re.search(r'<dl\b[^>]*meta[^>]*>(.*?)</dl>', raw or '', re.S)
    if not m: return None
    tags = []
    for div in re.findall(r'<div>(.*?)</div>', m.group(1), re.S):
        g = re.search(r'<dt[^>]*>(.*?)</dt>', div, re.S)
        if not g: continue
        grp = _txt(g.group(1))
        if grp in ('Related links', 'Share'): continue
        for href, lab in re.findall(r'<a[^>]*href="(/changelog\?[^"]+)"[^>]*>(.*?)</a>', div, re.S):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(href).query); key = next(iter(q.values()))[0] if q else ''
            lab = _txt(lab)
            if grp == 'Model':
                f = next((x for x in FAM if x.lower() in lab.lower()), None)
                if f: tags.append(('Model', f, 'label'))
            elif grp == 'Surface': tags.append(('Surface', SURF_MAP.get(key, lab), 'label'))
            elif grp == 'Account type': tags.append(('Account type', lab, 'label'))
            elif grp in ('Product', 'Feature', 'Department'): tags.append((grp, lab, 'label'))
    return tags
FAMS = 'Opus|Sonnet|Haiku|Fable|Mythos'
APOS = "(?:'s|" + chr(8217) + "s|s)?"
MV = r'([1-9]\d?(?:\.\d)?(?![\d.]\d)|Preview)'
MSTRONG = [re.compile(r'\bClaude(?:\s+' + MV + r')?\s+(' + FAMS + r')(?:\s+' + MV + r'(?![\d.]*\s*%))?' + APOS + r'\b'),
    re.compile(r'(?<![\w-])(' + FAMS + r')\s+' + MV + r'' + APOS + r'\b(?!\s*(?:%|percent|minutes|hours|days|x\b))'),
    re.compile(r'\bclaude-(opus|sonnet|haiku|fable|mythos)-(\d+)(?:-(\d{1,2}))?(?!\d)', re.I),
    re.compile(r'\bclaude-(\d)(?:-(\d))?-(opus|sonnet|haiku|fable|mythos)\b', re.I)]
MBARE = re.compile(r'(?<![\w-])(' + FAMS + r')' + APOS + r'(?![\w-])')
MCTX = re.compile(r'\b(models?|family|tier|Claude)\b')
def body_models(text):
    fams, vers = set(), set()
    for i, rx in enumerate(MSTRONG):
        for m in rx.finditer(text):
            g = m.groups()
            if i == 0: f, v = g[1], g[2] or g[0]
            elif i == 1: f, v = g[0], g[1]
            elif i == 2: f, v = g[0].capitalize(), g[1] + ('.' + g[2] if g[2] else '')
            else: f, v = g[2].capitalize(), g[0] + ('.' + g[1] if g[1] else '')
            fams.add(f)
            if v: vers.add('%s %s' % (f, v))
    for f in sorted(set(m.group(1) for m in MBARE.finditer(text)) - fams):
        ms = [m for m in MBARE.finditer(text) if m.group(1) == f]
        if any(MCTX.search(text[max(0, m.start() - 40):m.end() + 40]) for m in ms): fams.add(f)
    return fams, vers
ACTION_SRC = ('Claude changelog', 'Claude Platform release notes')  # product notes only: articles discuss changes, they do not announce them
ACTION_TITLE = re.compile(r"\b(breaking change|no longer|always on|requires?|required|(?:is|are) changing|changes? (?:on|to)|deprecat\w+|retir(?:e[sd]?|ing|ement)|sunset\w*|removed|end of (?:life|support))\b", re.I)
ACTION_BODY = re.compile(r"\b((?<!can include )(?<!may include )(?<!could include )breaking changes?|returns? (?:a |an )?(?:HTTP )?4\d\d\b|(?:will|now) (?:be )?(?:requires?|required|rejected|removed|retired|deprecated)|(?:is|are) (?:now )?(?:deprecated|retired)|(?:has |have |will )?start(?:s|ed|ing)? (?:to reject|rejecting)|no longer (?:supports?|supported|accepts?|accepted|works?|available|guarantees?)|(?:must|need to|should) (?:update|upgrade|migrate|switch|change|enable|re-?authenticate)|(?:update|migrate|upgrade|switch)\b[^.]{0,60}\bbefore\b|before you (?:switch|upgrade|migrate)|update your (?:SDK|code|integration|client)|check your pins)", re.I)
def needs_action(source, title, text, stage=None):
    """Deterministic: True when a product note says something existing stops working or has to be changed."""
    if source not in ACTION_SRC: return False
    return stage == 'deprecated' or bool(ACTION_TITLE.search(title or '')) or bool(ACTION_BODY.search((text or '')[:2500]))
SRC_RANK = {'Anthropic news': 50, 'claude.dev blog': 44, 'Boris Cherny blog': 44, 'Claude changelog': 42, 'Anthropic research': 40, 'Claude Platform release notes': 38, 'Claude status': 36, 'Claude Code changelog': 34, 'Claude blog': 30}
STORIES = 8  # how many new items get a written story in one run
def rank(e):
    """Importance of a new item, from its tags and source only. Higher gets a story first."""
    t = set((x[0], x[1]) for x in (e.get('tags') or []))
    if ('Release signal', 'Model release') in t: return 100
    if ('Release signal', 'Model retirement') in t: return 90
    return (80 if ('Action', 'Action needed') in t else 0) or SRC_RANK.get(e['source'], 30) + (4 if ('Stage', 'Generally available') in t else 0)
def order_by_rank(items):
    """Most important first, then newest. A release note that only repeats models already covered by a higher item drops to its source's normal rank."""
    def models(e): return frozenset(body_models(e['title'])[1])
    rs = sorted(items, key=lambda e: (e['date'], e['title']), reverse=True)
    rs.sort(key=lambda e: (-rank(e), -SRC_RANK.get(e['source'], 30), -len(models(e))))
    covered, score = set(), {}
    for e in rs:
        r = rank(e)
        if r == 100:
            if models(e) and models(e) <= covered: r = SRC_RANK.get(e['source'], 30)
            covered |= models(e)
        score[id(e)] = r
    return sorted(rs, key=lambda e: -score[id(e)])
def tag_item(source, title, text, raw=None, stage=None):
    out = []
    def add(g, v, b):
        if not any(x[0] == g and x[1] == v for x in out): out.append((g, v, b))
    t = body_of(text or ''); head = (title or '') + ' ' + t[:500]
    if source == 'Claude changelog':
        for x in (changelog_labels(raw) or []): add(*x)
        if stage: add('Stage', STAGE.get(stage, stage), 'label')
    # printed taxonomy on anthropic.com pages
    m = re.search(r'Topics(.*?)(?:See more|Related articles|$)', (text or '')[:1200], re.S)
    if source in ('Anthropic news', 'Anthropic research') and m:
        for f in FAM:
            if re.search(r'\bClaude %s\b' % f, m.group(1)): add('Model', f, 'label')
    if source == 'Anthropic research':
        mt = re.search(r'Team (%s)\b' % '|'.join(RESEARCH_AREAS), (text or '')[:900])
        if mt: add('Research area', mt.group(1), 'label')
        mm = re.search(r'Topics(.*?)See more', (text or '')[:900], re.S)
        if mm and re.search(r'\bAlignment\b', mm.group(1)): add('Research area', 'Alignment', 'label')
    if source in ('Anthropic news', 'Claude blog'):
        mc = re.search(r'Category ([A-Z][A-Za-z &]+?)(?: Product| Topics| Date| Published|$)', (text or '')[:1500])
        if mc and mc.group(1).strip() in ('Enterprise',): add('Account type', 'Enterprise', 'label')
    if source == 'Claude blog':
        mp = re.search(r'\bProduct (?!updates\b)(.{1,120}?) (?:Authors?|Category|Topics|Published|Date) ', (text or '')[:1500])
        if mp:
            for p in re.split(r',\s*', mp.group(1)): add('Product', p.strip(), 'label')
    # model family named in title (all sources) or short notes
    for f in FAM:
        if re.search(r'\b%s\b' % f, title or ''): add('Model', f, 'mentioned')
    if source in ('Claude Platform release notes', 'Claude status'):
        for f in FAM:
            if re.search(r'\b%s\b' % f, t): add('Model', f, 'mentioned')
    has_model = any(g == 'Model' for g, _, _ in out)
    # release vs retirement
    if has_model and re.search(r'\b(retire[sd]?|retirement|deprecat\w+|sunset\w*|leaves the model selector)\b', (title or '') + ' ' + (t[:400] if source == 'Claude Platform release notes' else ''), re.I):
        add('Release signal', 'Model retirement', 'mentioned')
    elif has_model and source != 'Claude status' and (
            (source == 'Anthropic news' and re.search(r'Category Models\b', (text or '')[:700]))
            or (re.match(r'(Introducing|Announcing)\b|.*\bis now available\b', title or '') and any(re.search(r'\b%s\b' % f, title or '') for f in FAM))):
        add('Release signal', 'Model release', 'mentioned')
    if needs_action(source, title, t, stage): add('Action', 'Action needed', 'mentioned')
    # surfaces named in text
    if source == 'Claude Code changelog': add('Surface', 'CLI', 'source')
    elif source != 'Claude changelog':
        if re.search(r'\bClaude (for|in) Chrome\b', head): add('Surface', 'Claude in Chrome', 'mentioned')
        if re.search(r'Microsoft 365|\bExcel, Word\b', title + ' ' + t[:300]): add('Surface', 'Microsoft 365', 'mentioned')
        if re.search(r'\b(Mac and Windows apps|desktop apps?|Claude Desktop)\b', head): add('Surface', 'Desktop app', 'mentioned')
        if re.search(r'\bmobile apps?\b|\biOS\b|\bAndroid\b', head): add('Surface', 'Mobile app', 'mentioned')
    # plans and account types named as phrases
    P = r'(?:Free|Pro|Max|Ultra|Team|Enterprise)'
    if source not in ('Claude Code changelog', 'Claude changelog'):
        for mm in re.finditer(r'(?:Claude )?(%s(?:,? (?:and |or )?(?:select )?%s)*)(?: (?:plans?|users|organizations|members|admins|owners))\b' % (P, P), t):
            for p in re.findall(P, mm.group(1)): add('Plan' if p in ('Free', 'Pro', 'Max', 'Ultra') else 'Account type', p, 'mentioned')
        for mm in re.finditer(r'\bClaude (Pro|Max|Ultra|Team|Enterprise)\b(?! Frontier| Admin)', t):
            p = mm.group(1); add('Plan' if p in ('Pro', 'Max', 'Ultra') else 'Account type', p, 'mentioned')
    if source == 'Claude Platform release notes' and not re.search(r'claude\.ai', t): add('Account type', 'API', 'source')
    bf, bv = body_models((title or '') + ' \n ' + t)
    for f in FAM:
        if f in bf: add('Model', f, 'body')
    for v in sorted(bv): add('Model version', v, 'body')
    return out
W = BASE + '/work/'
OUT = os.environ.get('CM_OUT') or os.getcwd()  # where build puts the two files to upload
def _rd(name):
    return open(W + name, encoding='utf-8').read() if os.path.exists(W + name) else None
RECON, FEEDFAIL = {}, []
def norm(x): return re.sub(r'\s+', ' ', x.strip().lower())
LOG_DAYS = 10  # items older than the 7-day window can never be listed again, so the log keeps a little more than that
STATE_OPTIONAL = bool(os.environ.get('CM_STATE_OPTIONAL'))  # test seam: run without a log (the layout canary)
RUNF = re.compile(r'^cm-run-(\d{8}T\d{4}Z)-n(\d+)(-g\d+)?\.json$')
HEX16 = re.compile(r'^[0-9a-f]{16}$')
def hk(x): return hashlib.sha256(norm(x or '').rstrip('/').encode()).hexdigest()[:12]
def log_sum(days): return hashlib.sha256(json.dumps(days, sort_keys=True, separators=(',', ':')).encode()).hexdigest()[:16]
def load_run(path):
    """Read one run file: either the file itself or a saved result of Drive's read_file_content (JSON whose fileContent is markdown-escaped)."""
    t = open(path, encoding='utf-8').read(); title = os.path.basename(path)
    j = json.loads(t)
    if isinstance(j, dict) and 'fileContent' in j:
        title = j.get('title') or title
        j = json.loads(re.sub(r'\\([!-/:-@\[-`{-~])', r'\1', j['fileContent']))  # one backslash before any punctuation is Drive's; a real one arrives doubled
    if not isinstance(j, dict) or 'items' not in j or 'run_at' not in j: raise ValueError('not a run file')
    return title, j
def merge_log(days, more):
    for d, rows in more.items():
        have = days.setdefault(d, [])
        for r in rows:
            if list(r) not in have: have.append(list(r))
    return days
def item_rows(items):
    out = {}
    for it in items: out.setdefault(it['date'], []).append([hk(it['url']) if it.get('url') else '', hk(it['title']) if it.get('source') != SRC[7][0] else ''])
    return out  # incidents often share a title, so Claude status is matched by address only
def cmd_state(paths):
    """Build the log of known items from the newest run files. Every run file carries the log so far, so the newest one is enough; the second is a safety net."""
    for f in ('state.json', 'listing.json', 'new.json', 'run.json'):
        try: os.remove(W + f)
        except OSError: pass
    errs, runs = [], []
    if not paths: errs.append('no run file was given')
    for p in paths:
        try: title, j = load_run(p)
        except Exception as ex: errs.append('%s cannot be read as a run file (%s)' % (os.path.basename(p), str(ex)[:80])); continue
        m = RUNF.match(title)
        if not m: errs.append('%s is not named like a run file' % title); continue
        if int(m.group(2)) != len(j['items']): errs.append('%s should hold %s items but has %d' % (title, m.group(2), len(j['items'])))
        lg = j.get('log')
        if lg is not None and (not isinstance(lg, dict) or lg.get('sum') != log_sum(lg.get('days'))): errs.append('the log inside %s does not match its checksum' % title)
        runs.append((m.group(1), title, j))
    runs.sort(key=lambda r: r[0], reverse=True)
    if runs and not errs:
        if not runs[0][2].get('log'): errs.append('the newest run file %s carries no log' % runs[0][1])
        hs = (runs[0][2].get('health') or {}).get('hashes') or {}
        bad = [k for k in ('s%d' % i for i in range(1, 8)) if not HEX16.match(str(hs.get(k, '')))]
        if bad: errs.append('%s has no valid hash for %s' % (runs[0][1], ', '.join(bad)))
    if errs:
        print('STATE_INCOMPLETE: ' + '; '.join(errs)); print('STOP: the log is not usable, so new items cannot be told from old ones. Do not run any other step.'); sys.exit(3)
    days = {}
    for ts, title, j in runs: merge_log(merge_log(days, (j.get('log') or {}).get('days') or {}), item_rows(j['items']))
    age = (utcnow() - datetime.datetime.strptime(runs[0][0], '%Y%m%dT%H%MZ').replace(tzinfo=datetime.timezone.utc)).total_seconds() / 3600
    json.dump(dict(days=days, hashes=hs, files=[r[1] for r in runs], age_h=round(age, 1)), open(W + 'state.json', 'w'))
    print('STATE_OK files=%d known_items=%d newest=%s age_h=%.1f' % (len(runs), sum(len(v) for v in days.values()), runs[0][1], age))
    if age > 36: print('STATE_WARNING: the newest run file is %.0f hours old' % age)
def state():
    if os.path.exists(W + 'state.json'): return json.load(open(W + 'state.json'))
    if STATE_OPTIONAL: return dict(days={}, hashes={}, files=[], age_h=None)
    print('STATE_INCOMPLETE: the log was not loaded in this run'); sys.exit(3)
def known():
    ks, ts = set(), set()
    for rows in state()['days'].values():
        for k, t in rows: ks.add(k); ts.add(t)
    return ks - {''}, ts - {''}
def seen(e, ks, ts): return bool(e.get('url') and hk(e['url']) in ks) or (e.get('sid') != 7 and hk(e['title']) in ts)
def cmd_fetch():
    from concurrent.futures import ThreadPoolExecutor
    os.makedirs(MDIR, exist_ok=True)
    def go(n):
        if n > 10:
            m = n - 10; code, body = fetch(FEED[m], 1500000); open(MDIR + '/f%d.xml' % m, 'w', encoding='utf-8').write(body); return 'f%d' % m, code, len(body)
        code, body = fetch(SRC[n][1], 1500000); open(MDIR + '/s%d.html' % n, 'w', encoding='utf-8').write(body); return str(n), code, len(body)
    with ThreadPoolExecutor(6) as ex:
        st = {}
        for n, code, ln in ex.map(go, [1, 2, 3, 4, 5, 6, 14, 15, 16, 17, 18, 19]): print('%s http=%s bytes=%d' % (n if n[0] == 'f' else 'S' + n, code, ln)); st[n] = code
    json.dump(st, open(W + 'http.json', 'w'))
def sitemap_check(today, res):
    from concurrent.futures import ThreadPoolExecutor
    lo = (today - datetime.timedelta(days=7)).isoformat()
    info = dict(http=None, in_window=0, fetched=0, added=0, dropped_old=0, failed=0)
    code, xml = fetch(SITEMAP, 4000000); info['http'] = code
    if not code.startswith('2') or '<urlset' not in xml: return [], info
    ks, ts = known()
    listed = set(norm(e['url'] or '').rstrip('/') for n in res for e in res[n]['window'])
    todo = []
    for blk in re.findall(r'<url>(.*?)</url>', xml, re.S):
        l = re.search(r'<loc>([^<]+)</loc>', blk); m = re.search(r'<lastmod>([^<]+)</lastmod>', blk)
        if not l or not m: continue
        u = l.group(1).strip().split('?')[0].rstrip('/')
        if not re.match(r'^https://www\.anthropic\.com/(research|news)/[^/]+$', u): continue
        if m.group(1)[:10] < lo: continue
        info['in_window'] += 1
        if norm(u) in listed or hk(u) in ks: continue
        todo.append(u)
    todo = todo[:60]
    def go(u):
        try: return u, item(u)
        except Exception: return u, None
    out = []
    with ThreadPoolExecutor(8) as ex:
        for u, r in ex.map(go, todo):
            if not r or not r[0].startswith('2'): info['failed'] += 1; continue
            info['fetched'] += 1; code, pub, txt, title = r
            if not pub or not (lo <= pub <= today.isoformat()): info['dropped_old'] += 1; continue
            sid = 3 if '/research/' in u else 2
            if hk(title) in ts: continue
            out.append(dict(date=pub, title=title or u, url=u, text='', origin='sitemap', source=SRC[sid][0], sid=sid)); info['added'] += 1
    return out, info
def cmd_list(brief=False):
    state()
    today = utcnow().date(); res = build(today)
    st = json.load(open(W + 'http.json')) if os.path.exists(W + 'http.json') else {}
    problems = []
    for n in SID:
        r = res[n]; print('S%d %s extracted=%d in_window=%d hash=%s' % (n, SRC[n][0], r['all'], len(r['window']), r['hash']))
        hk = 'f%d' % n if n in FEEDONLY else str(n)
        if not str(st.get(hk, '')).startswith('2'): problems.append('source %d http %s' % (n, st.get(hk)))
        elif r['all'] == 0: problems.append('source %d returned no entries (page layout may have changed)' % n)
        for e in ([] if brief else r['window']): print('%d | %s | %s | %s | %s' % (n, e['date'], e['title'][:140], e['url'] or 'none', e['origin']))
    for k in sorted(RECON): print('RECON %s html_in_window=%d feed_in_window=%d only_html=%s only_feed=%s feed_lag=%s page_omits=%s' % (k, RECON[k]['html'], RECON[k]['feed'], RECON[k]['only_html'], RECON[k]['only_feed'], RECON[k]['feed_lag'], RECON[k]['page_omits']))
    for n in (4, 5, 6, 7, 8, 9):
        if not str(st.get('f%d' % n, '')).startswith('2'): problems.append('feed %d http %s' % (n, st.get('f%d' % n)))
    for n in FEEDFAIL: problems.append('feed %d empty or unreadable' % n)
    for k in RECON:
        if RECON[k]['html_total'] == 0: problems.append('source %s page parser found nothing (layout may have changed; feed used)' % k)
    sm, info = sitemap_check(today, res)
    print('SITEMAP http=%s in_window=%d fetched=%d added=%d dropped_old=%d failed=%d' % (info['http'], info['in_window'], info['fetched'], info['added'], info['dropped_old'], info['failed']))
    if not str(info['http']).startswith('2'): problems.append('sitemap http %s' % info['http'])
    for e in ([] if brief else sm): print('SM | %s | %s | %s | %s' % (e['sid'], e['date'], e['title'][:140], e['url']))
    print('PROBLEMS:', '; '.join(problems) if problems else 'none')
    json.dump(dict(today=today.isoformat(), problems=sorted(set(problems)), sitemap=info, sm=sm, recon=RECON, res={str(n): dict(all=res[n]['all'], hash=res[n]['hash'], window=res[n]['window']) for n in res}), open(W + 'listing.json', 'w'), ensure_ascii=False)
def cmd_new():
    prev = state()['hashes']; L = json.load(open(W + 'listing.json')); ks, ts = known()
    skipped, cand, byk = [], [], 0
    for n in SID:
        r = L['res'][str(n)]
        if prev.get('s%d' % n) == r['hash']: skipped.append(n); continue
        for e in r['window']:
            if seen(e, ks, ts): byk += 1; continue
            cand.append(e)
    have = set(norm(e['url'] or '').rstrip('/') for e in cand)
    for e in L.get('sm', []):
        k = norm(e['url']).rstrip('/')
        if k in have or seen(e, ks, ts): continue
        cand.append(e)
    own = lambda e: 0 if (e['sid'] == 3) == ('/research/' in (e['url'] or '')) else 1  # an article listed by both News and Research belongs to the one its address names
    cand = uniq(sorted(cand, key=own))
    cand.sort(key=lambda e: (e['date'], e['title']), reverse=True)
    from concurrent.futures import ThreadPoolExecutor
    def page(u):
        try: return u, item(u)
        except Exception: return u, None
    with ThreadPoolExecutor(8) as ex: PAGES = dict(ex.map(page, [e['url'] for e in cand if e['sid'] in STORY_PAGE and e['url']][:40]))
    for e in cand:
        pg = PAGES.get(e['url']) if e['sid'] in STORY_PAGE else None
        try: e['tags'] = tag_item(e['source'], e['title'], (pg[2][:6000] if pg else '') or e.get('text') or '', RAWP.get(e['url']), e.get('stage'))
        except Exception as ex2: e['tags'] = None; print('TAG_ERROR', e['title'][:80], ex2)
    items, mism, stories = [], [], 0
    for e in order_by_rank(cand):
        e = dict(e); e['id'] = 'i%d' % (len(items) + 1); e['status'] = 'cap'; e['verified'] = 'listing'
        if stories < STORIES:
            if e['url'] and e['sid'] in STORY_PAGE:
                code, pub, txt, _t = PAGES.get(e['url']) or page(e['url'])[1] or ('0', None, '', '')
                if pub and pub != e['date']: mism.append((e['title'], e['date'], pub)); continue
                good = code.startswith('2') and len(txt) > 200
                e['text'] = txt[:6000]; e['verified'] = 'page' if good else 'listing'; e['status'] = 'story' if good else 'headline_only'; e['page_date'] = pub
            elif e['url'] and e['sid'] in (5, 6, 7) and e.get('text'): e['status'] = 'story'; e['verified'] = 'page'
            else: e['status'] = 'headline_only'; e['text'] = e.get('text', '')
            stories += e['status'] == 'story'
        items.append(e)
    json.dump(items, open(W + 'new.json', 'w'), ensure_ascii=False)
    print('SKIPPED_UNCHANGED_SOURCES', skipped); print('ALREADY_LOGGED', byk); print('NEW', len(items)); print('ACTION_NEEDED', [e['id'] for e in items if any(x[1] == 'Action needed' for x in (e['tags'] or []))]); print('DATE_MISMATCH_DROPPED', mism)
    for e in items:
        print('--- %s | %s | %s | %s | %s | %s | %s' % (e['id'], e['source'], e['date'], e['title'][:140], e['url'] or 'none', e['status'], e['origin']))
        if e['status'] == 'story': print('TEXT:', body_of(e['text']).strip()[:3500])  # without the list of other entries that changelog pages append
def cmd_build(model):
    known_state = state(); prev = known_state['hashes']
    L = json.load(open(W + 'listing.json')); st = json.load(open(W + 'http.json')); items = json.load(open(W + 'new.json'))
    S = json.load(open(W + 'stories.json')) if os.path.exists(W + 'stories.json') else {}
    now = utcnow(); out, unver = [], 0
    for e in items:
        g = S.get(e['id'], {}); txt = re.sub(r'\s+', ' ', e.get('text', '')); q = []
        for x in g.get('quotes', []):
            x = re.sub(r'\s+', ' ', html.unescape(x)).strip()
            if x and len(x.split()) < 15 and x in txt: q.append(x)
        ok = e['status'] == 'story' and q and g.get('what_changed')
        if not ok and e['status'] == 'story': e['status'] = 'headline_only'
        if e['verified'] != 'page': unver += 1
        out.append(dict(key=e['url'] or '%s::%s::%s' % (e['source'], e['date'], e['title']), source=e['source'], date=e['date'], title=e['title'], url=e['url'], verified=e['verified'], found_via=e.get('origin', ''),
            summary=dict(what_changed=g.get('what_changed', '') if ok else '', why_it_matters=g.get('why_it_matters', '') if ok else '', who_affected=g.get('who_affected', '') if ok else '', status='verified' if ok else e['status']),
            evidence=[dict(quote=x, url=e['url']) for x in q] if ok else [], tags=[list(x) for x in e['tags']] if e.get('tags') is not None else None))
    sc = [dict(id=n, url=SRC[n][1], http=st.get('f%d' % n if n in FEEDONLY else str(n)), feed_http=st.get('f%d' % n), extracted=len(L['res'][str(n)]['window']), hash=L['res'][str(n)]['hash'], skipped_unchanged=prev.get('s%d' % n) == L['res'][str(n)]['hash']) for n in SID]
    run = dict(run_at=now.strftime('%Y-%m-%dT%H:%M:%SZ'), model=model, sources_checked=sc, new_count=len(out), items=out,
        health=dict(fetched=sum(1 for n in SID if str(st.get('f%d' % n if n in FEEDONLY else str(n), '')).startswith('2')), undated_skipped=0, unverified=unver, tagging=dict(rules='v3', items=len(out), tagged=sum(1 for o in out if o['tags']), untagged=sum(1 for o in out if o['tags'] == []), errors=sum(1 for o in out if o['tags'] is None)), problems=L.get('problems', []), sitemap=L.get('sitemap', {}), recon=L.get('recon', {}), hashes={'s%d' % n: L['res'][str(n)]['hash'] for n in SID}, state=dict(gated=2, files=len(known_state['files']), lines=sum(len(v) for v in known_state['days'].values()), age_h=known_state['age_h']), state_files=known_state['files']))
    oldest = (now.date() - datetime.timedelta(days=LOG_DAYS)).isoformat()
    days = dict((d, v) for d, v in sorted(merge_log(json.loads(json.dumps(known_state['days'])), item_rows(out)).items()) if d >= oldest)
    run['log'] = dict(v=1, days=days, sum=log_sum(days))
    txt = json.dumps(run, ensure_ascii=False, separators=(",", ":")); open(W + 'run.json', 'w', encoding='utf-8').write(txt)
    t0 = _rd('t0'); ts = now.strftime('%Y%m%dT%H%MZ')
    budget = dict(run_at=run['run_at'], model=model, requests='unknown', tokens=dict(uncached_in='unknown', cache_write='unknown', cache_read='unknown', out='unknown'), max_request_context='unknown', first_request_context='unknown', est_cost_usd='unknown',
        drive_calls=1 + len(known_state['files']) + 2, wall_time_s=int(now.timestamp()) - int(t0) if t0 and t0.strip().isdigit() else 'unknown', cost_basis='not measurable in-run; drive_calls = 1 search, the reads and 2 uploads')
    for kind, name, body in (('RUN', 'cm-run-%s-n%d-g2.json' % (ts, len(out)), txt), ('BUDGET', 'cm-budget-%s-cunknown.json' % ts, json.dumps(budget))):
        path = os.path.join(OUT, name); open(path, 'w', encoding='utf-8').write(body); raw = body.encode('utf-8')
        print('%s_FILE title=%s bytes=%d\n%s_CONTENT sha256:%s:%s' % (kind, name, len(raw), kind, hashlib.sha256(raw).hexdigest(), path))
    print('STORIES_KEPT %d of %d' % (sum(1 for o in out if o['summary']['status'] == 'verified'), sum(1 for e in items if e.get('text') and e['status'] in ('story', 'headline_only'))))
def cmd_run(paths):
    """The whole mechanical part in one command: log, download, list (counts only), new items."""
    cmd_state(paths); cmd_fetch(); cmd_list(True); cmd_new()
if __name__ == '__main__':
    c = sys.argv[1]
    {'fetch': cmd_fetch, 'list': cmd_list, 'new': cmd_new, 'state': lambda: cmd_state(sys.argv[2:]), 'run': lambda: cmd_run(sys.argv[2:]), 'build': lambda: cmd_build(sys.argv[2])}[c]()
