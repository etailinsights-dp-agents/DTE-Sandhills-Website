#!/usr/bin/env python3
"""Site-wide sweep of a built Sandhills site. Usage: sweep.py <repo> <site_dir>
Every HTML page: title, one H1, description, canonical (self, www, no trailing slash) unless noindex,
GTM present twice when gtm_id is set (absent otherwise), JSON-LD parses with the expected types,
internal links and #anchors resolve the way GitHub Pages serves them (/x -> x.html), images exist
(src, every srcset candidate and og:image),
tel: links match _config.yml, new-tab links carry noopener, no Hibu leftovers or template filler in
the source, no em/en dashes, ellipsis characters, curly quotes or dollar amounts in visible text, FAQ-only
towns not repeating service_area. Prints a page table."""
import json, os, re, sys, yaml
from html.parser import HTMLParser

REPO, SITE = sys.argv[1], sys.argv[2]
cfg = yaml.safe_load(open(os.path.join(REPO, '_config.yml')))
BASE = cfg['url']
TELS = {'tel:' + cfg['phone_tel'], 'tel:' + cfg['phone_local_tel']}
GTM = cfg.get('gtm_id') or ''
STAGING = cfg.get('staging') is True  # staging: every page must be noindex
NOINDEX = {'/typ', '/404.html', '/request-call-back-form', '/hibu-video-splash', '/hibu-eng-menu'}
REDIRECT = {'/request-call-back-form', '/hibu-video-splash', '/hibu-eng-menu'}
LEFTOVERS = ['hibuwebsites', 'hibustudio', 'budurl', 'b.link/', 'Bullet text', 'Lorem', 'Phasellus', 'Keyword Term', 'Keyword in City',
             'Title or Question', 'Form Button', 'Hibu Plumbers', 'Gallery Heading', 'Spout Spring, VA', 'GTM-W487CGFD', '{{', '{%']
NOT_SAID = {  # Darren's decisions, Oct 2026: phrase (lowercase) -> reason
    'diabetic alert': 'Sandhills does not train diabetic alert dogs',
    'e-collar': 'method wording follows the corporate site, which names no training tools',
    'electronic collar': 'method wording follows the corporate site, which names no training tools',
    'shock collar': 'method wording follows the corporate site, which names no training tools',
    'remote collar': 'method wording follows the corporate site, which names no training tools'}
SCHEMA = {'/': ['LocalBusiness', 'WebSite'], '/faqs': ['BreadcrumbList', 'FAQPage']}
services = [s['slug'] for s in yaml.safe_load(open(os.path.join(REPO, '_data', 'services.yml')))]
def front(slug):
    return yaml.safe_load(open(os.path.join(REPO, slug + '.md'), encoding='utf-8').read().split('---')[1]) or {}
for s in services: SCHEMA['/' + s] = sorted(['BreadcrumbList', 'Service'] + (['FAQPage'] if front(s).get('faqs') else []))

for q in yaml.safe_load(open(os.path.join(REPO, '_data', 'faqs.yml'))):  # FAQ-only towns must not repeat the sitewide list
    dup = set(q.get('towns_extra') or []) & set(cfg['service_area'])
    if dup: sys.exit(f'FAIL: towns_extra repeats service_area towns {sorted(dup)}; delete them from _data/faqs.yml')

pages = {}
for root, _, files in os.walk(SITE):
    for f in files:
        if not f.endswith('.html'): continue
        rel = os.path.relpath(os.path.join(root, f), SITE).replace(os.sep, '/')
        url = '/' if rel == 'index.html' else ('/404.html' if rel == '404.html' else '/' + rel[:-5])
        pages[url] = open(os.path.join(root, f), encoding='utf-8').read()

class P(HTMLParser):
    def __init__(s):
        super().__init__(convert_charrefs=True); s.ids = set(); s.links = []; s.imgs = []; s.text = []; s.skip = 0; s.h1 = 0
    def handle_starttag(s, t, a):
        a = dict(a)
        if 'id' in a: s.ids.add(a['id'])
        if t == 'a' and a.get('href'): s.links.append(a)
        if t == 'img': s.imgs.append(a)
        if t in ('script', 'style', 'noscript'): s.skip += 1
        if t == 'h1': s.h1 += 1
    def handle_endtag(s, t):
        if t in ('script', 'style', 'noscript'): s.skip -= 1
    def handle_data(s, d):
        if not s.skip: s.text.append(d)

parsed = {}
for url, h in pages.items():
    p = P(); p.feed(re.sub(r'<!--.*?-->', '', h, flags=re.S)); parsed[url] = p

def target(path):
    if path in pages: return path
    if path.endswith('/') and path.rstrip('/') in pages: return None  # GitHub Pages would 404 /x/ when only x.html exists
    return None

rows, fails, warns = [], [], []
for url in sorted(pages):
    h, p = pages[url], parsed[url]; f = []
    title = re.search(r'<title>(.*?)</title>', h, re.S)
    desc = re.search(r'<meta name="description" content="(.*?)"', h)
    canon = re.search(r'<link rel="canonical" href="(.*?)"', h)
    robots = re.search(r'<meta name="robots" content="(.*?)"', h)
    noindex = bool(robots and 'noindex' in robots.group(1))
    if not title: f.append('no title')
    if p.h1 != 1: f.append(f'{p.h1} h1')
    if url not in REDIRECT:
        if not desc: f.append('no description')
        elif not 70 <= len(desc.group(1)) <= 160: warns.append(f'{url}: description {len(desc.group(1))} chars')
        if GTM and h.count(GTM) != 2: f.append(f'GTM {GTM} count {h.count(GTM)}')
        if not GTM and 'googletagmanager.com/gtm.js' in h: f.append('GTM snippet present but gtm_id is empty')
    if url in NOINDEX or STAGING:
        if not noindex: f.append('must be noindex' + (' (staging)' if STAGING else ''))
    elif noindex: f.append('noindex on a public page')
    if url not in NOINDEX:
        if not canon or canon.group(1) != BASE + url: f.append(f'canonical {canon.group(1) if canon else None} (want {BASE + url})')
    types = []
    for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
        try: d = json.loads(b); types.append(d['@type'])
        except Exception as e: f.append(f'JSON-LD parse: {e}'); continue
        if d['@type'] == 'FAQPage':  # every question needs a question and an answer, and each must show on the page
            for q in d.get('mainEntity', []):
                qn, qa = q.get('name'), (q.get('acceptedAnswer') or {}).get('text')
                if not qn or not qa: f.append(f'FAQ entry missing its question or answer: {(qn or qa or "")[:50]!r}')
                elif re.sub(r'\s+', ' ', qn) not in re.sub(r'\s+', ' ', ' '.join(p.text)): f.append(f'FAQ question not visible: {qn[:50]!r}')
    if url in SCHEMA and sorted(types) != SCHEMA[url]: f.append(f'schema {sorted(types)} (want {SCHEMA[url]})')
    for a in p.links:
        href = a['href']
        if href.startswith('tel:'):
            if href not in TELS: f.append('tel ' + href)
            continue
        if href.startswith(('mailto:', 'sms:')): continue
        if href.startswith('http') and not href.startswith(BASE):
            if a.get('target') == '_blank' and 'noopener' not in (a.get('rel') or ''): f.append('no noopener ' + href)
            continue
        if href.startswith(BASE): href = href[len(BASE):] or '/'
        path, _, frag = href.partition('#'); path = path.split('?')[0]
        if not path:
            if frag and frag not in p.ids: f.append('missing anchor #' + frag)
            continue
        if path in ('/feed.xml', '/sitemap.xml'): continue
        t = target(path)
        if t is None and not os.path.exists(SITE + path): f.append('broken link ' + href); continue
        if frag and t and frag not in parsed[t].ids: f.append('missing anchor ' + href)
    for im in p.imgs:
        s = im.get('src', '')
        if 'alt' not in im: f.append('img without alt ' + s)
        if not s.startswith('http') and not os.path.exists(SITE + s): f.append('missing image ' + s)
        for cand in (im.get('srcset') or '').split(','):
            u = cand.strip().split(' ')[0]
            if u and not u.startswith('http') and not os.path.exists(SITE + u): f.append('missing srcset image ' + u)
    ogi = re.search(r'<meta property="og:image" content="(.*?)"', h)
    if ogi and ogi.group(1).startswith(BASE) and not os.path.exists(SITE + ogi.group(1)[len(BASE):]): f.append('missing og:image ' + ogi.group(1))
    for bad in LEFTOVERS:
        if bad in h: f.append('leftover ' + bad)
    text = ' '.join(p.text)
    for ch, n in [('—', 'em dash'), ('–', 'en dash'), ('…', 'ellipsis'), ('’', 'curly apostrophe'), ('“', 'curly quote')]:
        if ch in text: f.append(f'{n} in visible text')
    if re.search(r'\$\s?\d', text): f.append('dollar amount in visible text (no published pricing, Darren Oct 2026)')
    for phrase in NOT_SAID:
        if phrase in text.lower(): f.append(f'"{phrase}" in visible text ({NOT_SAID[phrase]})')
    rows.append((url, len(title.group(1)) if title else 0, len(desc.group(1)) if desc else 0, 'noindex' if noindex else 'index', ','.join(sorted(types))))
    fails += [f'{url}: {x}' for x in f]

print(f'{"page":34} title desc  robots  schema')
for r in rows: print(f'{r[0]:34} {r[1]:5} {r[2]:4}  {r[3]:7} {r[4]}')
for w in warns: print('warn: ' + w)
if fails:
    print('FAIL (%d)' % len(fails)); [print(' - ' + x) for x in fails]; sys.exit(1)
print(f'PASS: {len(pages)} pages swept')
