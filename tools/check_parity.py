#!/usr/bin/env python3
"""SEO parity check: the new build against Darren's wget mirror of the Hibu site (Oct 25, 2026).
Usage: check_parity.py <built_site_dir> <hibu_mirror_dir> [--changes tools/parity_changes.yml]

Proves, for every URL the Hibu site serves:
  1. the URL still answers on the new site (same path) or redirects to the intended page
  2. <title> and meta description are identical
  3. the H1 is the Hibu H1, or the planned new one where Hibu had none / a template H1
  4. every real sentence, list item and heading on the Hibu page is on the new page, word for word
     (straight quotes; whitespace collapsed). Hibu template filler is excluded by the JUNK list;
     deliberate edits are listed in EDITS and applied before comparing.
  5. the four URLs Hibu linked but never built now exist with one H1
With --changes, titles, descriptions and H1s are checked against the planned values in that file
instead of Hibu's, and Hibu text listed there under removed_text may be gone; everything else above
still applies, so any change not written down in the file fails.
The mirror is not in the repo (it holds Hibu form tokens); keep it beside the repo for this check."""
import json, os, re, sys
from bs4 import BeautifulSoup

SITE, MIRROR = sys.argv[1], sys.argv[2]
CHANGES = {}
if '--changes' in sys.argv:
    import yaml
    CHANGES = yaml.safe_load(open(sys.argv[sys.argv.index('--changes') + 1]))['pages']
BASE = 'https://www.dogtrainingpinehurst.com'
REDIRECTS = {'/request-call-back-form': '/schedule-free-assessment', '/hibu-video-splash': '/', '/hibu-eng-menu': '/contact'}
NEW_H1 = {  # Hibu had no H1 on these pages, or only Hibu's template H1 "Additional Areas Served"
    '/about': 'About Dog Training Elite of Sandhills', '/faqs': 'FAQs', '/reviews': 'Reviews', '/blog': 'Blog',
    '/careers': 'Careers', '/contact': 'Contact', '/schedule-free-assessment': 'Schedule Free Assessment',
    # Darren, launch day (Dec 18, 2026): the home headline replaces Hibu's "Dog Training Services"
    '/': 'Professional Dog Training in the Sandhills Area'}
DROPPED = {  # page-specific Hibu text deliberately absent, with the reason
    '/': {'Obedience Skills in Progress'},  # home gallery strip: Hibu showed only placeholder tiles; it returns when _data/gallery.yml has photos
    # Launch decision (PR #4): the site shows one number, (910) 338-2395, not Hibu's (910) 225-4401,
    # so the contact page has a single "Main Phone" line and no "Local Phone" line.
    '/contact': {'Main Phone: (910) 225-4401', 'Local Phone: (910) 338-2395'},
}
PREVIOUSLY_BROKEN = ['/anxiety-and-aggression', '/biting', '/serving-area', '/gallery']
EDITS = [  # (Hibu text, new text): dashes rewritten, the misspelled town fixed
    ('together—and', 'together, and'), ('called—no', 'called, no'), ('you—because', 'you, because'),
    ('Spout Spring, VA', 'Spout Springs, NC'), ('‑', '-'), ('—', ', ')]
JUNK = re.compile(r'^(Bullet text|Title or Question|Describe the item or answer the question.*|Gallery Heading H2|Button|View more|'
    r'Keyword Term H3|Keyword in City, ST|Free Text|Hours:|Hero Request Form|Recent Blog Posts|Reviews|Related Services|'
    r'Job Title (One|Two) Lorem Ipsum|.*[Ll]orem ipsum.*|Phasellus.*|Mauris dignissim.*|Products|Associations|Brands|Pickup and Delivery|'
    r'Holiday Hours|Request Form|Contact Us|Site Links|Job Listings|Application Form|Email to Apply|Upload Resume|Upload File|'
    r'Thank you for contacting us\..*|We will get back to you as soon as possible\.|We appreciate you contacting us\..*|One of our colleagues.*|Have a great day!|'
    r'Oops, there was an error sending your message\..*|Please try again later\.|Name:?\*?|Phone:?\*?|Email:?\*?|Message|Opt-In|City\*|Location\*|Services\*|'
    r'Contact Method\*|Years of Experience|Why You Should Join Our Team\?|I have read the Privacy Policy and Terms & Conditions\.|'
    r'Privacy Policy.*|Do Not Share My Information.*|Conditions of Use.*|Notice and Take Down Policy.*|Website Accessibility Policy.*|'
    r'© ?\d{4}.*|.*The content on this website is owned by us and our licensors.*|Powered by.*|Main Phone:|Local Phone:|Alternate Phone:|'
    r'Alternate Phone:.*|Payment Methods|Business Hours|Serving Area|Visit Us|Get Directions|Send a Message|Watch Video|Learn More|Call Us|Call or Text|'
    r'\(910\) \d{3}-\d{4}|Text Us|Schedule Free Assessment|Dog Training Services|Home|Careers|About|Contact|FAQs|Blog|Additional Areas Served|'
    r'Learn more about|Serving the|and surrounding areas|Services|Specialties|Payment Options|Languages|Good to Know|Accessibility|From the [Bb]usiness|'
    r'Year Established|Hibu.*|/hibu-video-splash|,|\.|\|)$', re.I)

def norm(s):
    for a, b in {'’': "'", '‘': "'", '“': '"', '”': '"', ' ': ' ', '﻿': ''}.items(): s = s.replace(a, b)
    return re.sub(r'\s+', ' ', s).strip()

def edit(s):
    for a, b in EDITS: s = s.replace(a, b)
    return re.sub(r'\s+', ' ', s).strip()

def soup(path):
    b = BeautifulSoup(open(path, encoding='utf-8').read(), 'lxml')
    return b

def units(b):
    b = BeautifulSoup(str(b), 'lxml')
    for t in b(['script', 'style', 'noscript', 'svg', 'form', 'select', 'option']): t.decompose()
    out = []
    for el in b.body.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'li', 'dt', 'dd', 'blockquote', 'summary']):
        if el.find(['p', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6']): continue
        t = norm(el.get_text(' '))
        if t and not JUNK.match(t) and t not in out: out.append(t)
    return out

def built_path(url):
    if url == '/': return os.path.join(SITE, 'index.html')
    return os.path.join(SITE, url.lstrip('/') + '.html')

def head(b):
    t = b.title.get_text() if b.title else None
    d = b.find('meta', attrs={'name': 'description'})
    h1s = [norm(h.get_text(' ')) for h in b.find_all('h1')]
    c = b.find('link', rel='canonical')
    return norm(t or ''), norm(d['content']) if d else None, h1s, (c['href'] if c else None)

fails, rows = [], []
for f in sorted(os.listdir(MIRROR)):
    if not f.endswith('.html'): continue
    url = '/' if f == 'index.html' else '/' + f[:-5]
    old = soup(os.path.join(MIRROR, f))
    bp = built_path(url)
    if not os.path.exists(bp):
        fails.append(f'{url}: no page on the new site'); continue
    new = soup(bp)
    if url in REDIRECTS:
        tgt = REDIRECTS[url]
        refresh = new.find('meta', attrs={'http-equiv': 'refresh'})
        canon = new.find('link', rel='canonical')
        ok = refresh and refresh['content'].endswith('url=' + tgt) and canon and canon['href'] == BASE + tgt
        if not ok: fails.append(f'{url}: should redirect to {tgt}')
        rows.append((url, 'redirect -> ' + tgt, '', '', ''))
        continue
    ot, od, oh1, _ = head(old)
    nt, nd, nh1, nc = head(new)
    plan = CHANGES.get(url, {})
    removed = tuple(plan.get('removed_text', [])) + (tuple(oh1) if plan.get('h1') else ())  # a planned H1 replaces Hibu's
    if plan.get('title', ot) != nt: fails.append(f'{url}: title {nt!r} (want {plan.get("title", ot)!r})')
    if plan.get('description', od) != nd: fails.append(f'{url}: description {nd!r} (want {plan.get("description", od)!r})')
    want_h1 = plan.get('h1') or NEW_H1.get(url, oh1[0] if oh1 else None)
    if nh1 != [want_h1]: fails.append(f'{url}: H1 {nh1} (want [{want_h1!r}])')
    if nc != BASE + url: fails.append(f'{url}: canonical {nc}')
    ntext = norm(new.body.get_text(' ')).casefold()  # case is styling (Hibu stores some headings in capitals)
    if url == '/faqs':  # the accordion answers live in FAQPage JSON-LD on Hibu
        for j in old.find_all('script', type='application/ld+json'):
            d = json.loads(j.string)
            if d.get('@type') == 'FAQPage':
                for q in d['mainEntity']:
                    for t in (q['name'], re.sub(r'<[^>]+>', '', q['acceptedAnswer']['text'])):
                        if edit(norm(t)).casefold() not in ntext and not edit(norm(t)).startswith(removed): fails.append(f'{url}: FAQ text missing: {t[:70]!r}')
    missing = [u for u in units(old) if edit(u).casefold() not in ntext and u not in DROPPED.get(url, set()) and not edit(u).startswith(removed)]
    for m in missing: fails.append(f'{url}: Hibu text missing: {m[:90]!r}')
    rows.append((url, 'same', 'same' if ot == nt else 'planned', ('new: ' + want_h1) if want_h1 not in oh1 else 'same', f'{len(units(old)) - len(missing)}/{len(units(old))}'))

for url in PREVIOUSLY_BROKEN + ['/schedule-free-assessment']:
    bp = built_path(url)
    if not os.path.exists(bp): fails.append(f'{url}: missing'); continue
    _, d, h1s, c = head(soup(bp))
    if len(h1s) != 1 or not d or c != BASE + url: fails.append(f'{url}: needs one H1, a description and a self canonical')
    rows.append((url, 'new page' if url != '/schedule-free-assessment' else 'same (not in mirror)', '', h1s[0] if h1s else '', ''))

print(f'{"url":34} {"status":34} {"title":8} {"h1":40} copy')
for r in rows: print(f'{r[0]:34} {r[1]:34} {r[2]:8} {r[3][:40]:40} {r[4]}')
if fails:
    print('FAIL (%d)' % len(fails)); [print(' - ' + x) for x in fails]; sys.exit(1)
if CHANGES: print(f'PASS: {len(rows)} URLs; every Hibu URL answers, titles/descriptions/H1s match the plan, all Hibu copy present except planned rewrites')
else: print(f'PASS: {len(rows)} URLs; every Hibu URL answers, titles and descriptions identical, all Hibu copy present')
