#!/usr/bin/env python3
"""Minimal Jekyll emulator for verification: Liquid subset + front matter + layouts + includes + _data + posts.
Usage: jbuild.py <repo_dir> <out_dir>

Extended from the Wilmington toolkit (same output for the Wilmington repo, proved by a byte-for-byte
rebuild). Covers exactly the Liquid these sites use:
  output  {{ x | filter: arg }}  filters: jsonify absolute_url escape default date date_to_xmlschema
          where sort size first upcase downcase replace append prepend strip join
  tags    if / elsif / else / unless / for (with limit:N, forloop.*) / assign / include (with params)
  tests   == != contains > <, joined by `and` / `or`
  site    _config.yml + site.data (_data/*.yml) + site.posts + site.pages + site.time
Permalinks: "/x/" -> x/index.html ; "/x" (no extension) -> x.html, as Jekyll writes it and GitHub
Pages serves it at /x. Markdown via the globally installed `marked` (close to, not identical to, kramdown).
"""
import datetime, html, json, os, re, shutil, subprocess, sys, yaml

REPO, OUT = sys.argv[1], sys.argv[2]
MARKED = '/home/claude/.npm-global/lib/node_modules/marked'

def md(text):
    js = "const {marked}=require(%r);let s='';process.stdin.on('data',d=>s+=d).on('end',()=>process.stdout.write(marked.parse(s)))" % MARKED
    return subprocess.run(['node', '-e', js], input=text, capture_output=True, text=True, check=True).stdout

def split_fm(text):
    m = re.match(r'^---\s*\n(.*?)\n---\s*\n?', text, re.S)
    if not m:
        m2 = re.match(r'^---\s*\n---\s*\n?', text)
        if m2: return {}, text[m2.end():]
        return None, text
    return (yaml.safe_load(m.group(1)) or {}), text[m.end():]

# ---------------- Liquid subset ----------------
TOK = re.compile(r'(\{\{.*?\}\}|\{%.*?%\})', re.S)

def lookup(ctx, path):
    path = path.strip()
    if (path.startswith('"') and path.endswith('"')) or (path.startswith("'") and path.endswith("'")):
        return path[1:-1]
    if re.fullmatch(r'-?\d+', path): return int(path)
    if path in ('true', 'false'): return path == 'true'
    if path in ('nil', 'null'): return None
    if path == 'empty': return ''
    cur = ctx
    for part in path.split('.'):
        if isinstance(cur, dict): cur = cur.get(part)
        elif isinstance(cur, list) and part == 'size': cur = len(cur)
        elif isinstance(cur, list) and part == 'first': cur = cur[0] if cur else None
        else: return None
    return cur

def split_args(s):
    return [a.strip() for a in re.findall(r'\s*("[^"]*"|\'[^\']*\'|[^,]+)', s)]

def apply_filter(val, name, args, ctx):
    a = [lookup(ctx, x) for x in args]
    if name == 'jsonify': return json.dumps(val, ensure_ascii=False)
    if name == 'absolute_url': return ctx['site']['url'].rstrip('/') + (val or '')
    if name == 'escape': return html.escape(str(val), quote=True) if val is not None else ''
    if name == 'default': return val if val not in (None, '', False) else a[0]
    if name == 'date':
        fmt = a[0].replace('%-d', str(val.day))
        return val.strftime(fmt)
    if name == 'date_to_xmlschema': return val.isoformat()
    if name == 'where':  # Jekyll: a list-valued property matches when it contains the value
        return [x for x in (val or []) if x.get(a[0]) == a[1] or (isinstance(x.get(a[0]), list) and a[1] in x.get(a[0]))]
    if name == 'sort': return sorted(val or [], key=lambda x: x.get(a[0]) or '')
    if name == 'size': return len(val or [])
    if name == 'first': return (val or [None])[0]
    if name == 'upcase': return str(val).upper()
    if name == 'downcase': return str(val).lower()
    if name == 'replace': return str(val).replace(str(a[0]), str(a[1]))
    if name == 'append': return str(val if val is not None else '') + str(a[0])
    if name == 'prepend': return str(a[0]) + str(val if val is not None else '')
    if name == 'strip': return str(val).strip()
    if name == 'join': return str(a[0]).join(str(x) for x in (val or []))
    raise ValueError('unsupported filter: ' + name)

def evaluate(expr, ctx):
    parts = [p.strip() for p in re.split(r'\|(?=(?:[^"]*"[^"]*")*[^"]*$)', expr)]
    val = lookup(ctx, parts[0])
    for f in parts[1:]:
        name, _, rest = f.partition(':')
        val = apply_filter(val, name.strip(), split_args(rest) if rest.strip() else [], ctx)
    return val

def test(clause, ctx):
    m = re.match(r'(.+?)\s+(contains)\s+(.+)', clause) or re.match(r'(.+?)\s*(==|!=|>|<)\s*(.+)', clause)
    if m:
        l, op, r = evaluate(m.group(1), ctx), m.group(2), evaluate(m.group(3), ctx)
        if op == '==': return l == r
        if op == '!=': return l != r
        if op == 'contains': return l is not None and r in l
        if op == '>': return (l or 0) > (r or 0)
        if op == '<': return (l or 0) < (r or 0)
    v = evaluate(clause, ctx)
    return v not in (None, False, '', [])

def cond(expr, ctx):
    # Liquid evaluates and/or right to left without precedence; these templates never mix them.
    if ' or ' in expr: return any(test(c, ctx) for c in expr.split(' or '))
    return all(test(c, ctx) for c in expr.split(' and '))

def parse(tokens, i=0, stop=()):
    nodes = []
    while i < len(tokens):
        t = tokens[i]
        if t.startswith('{%'):
            body = t[2:-2].strip(); word = body.split()[0]
            if word in stop: return nodes, i
            if word in ('if', 'unless'):
                branches = []  # list of (kind, expr, children)
                kind, expr = word, body[len(word):].strip()
                while True:
                    children, i = parse(tokens, i + 1, ('elsif', 'else', 'end' + word))
                    branches.append((kind, expr, children))
                    nb = tokens[i][2:-2].strip(); nw = nb.split()[0]
                    if nw == 'end' + word: break
                    kind, expr = (nw, nb[len(nw):].strip())
                nodes.append(('cond', word, branches))
            elif word == 'for':
                children, i = parse(tokens, i + 1, ('endfor',))
                nodes.append(('for', body[3:].strip(), children))
            elif word == 'assign':
                nodes.append(('assign', body[6:].strip(), None))
            elif word == 'include':
                nodes.append(('include', body[7:].strip(), None))
            else:
                raise ValueError('unsupported tag: ' + body)
        elif t.startswith('{{'):
            nodes.append(('out', t[2:-2].strip(), None))
        else:
            nodes.append(('text', t, None))
        i += 1
    if stop: raise ValueError('unclosed block, expected ' + str(stop))
    return nodes, i

INCLUDES = {}

def run(nodes, ctx):
    out = []
    for kind, arg, kids in nodes:
        if kind == 'text': out.append(arg)
        elif kind == 'out':
            v = evaluate(arg, ctx); out.append('' if v is None else str(v))
        elif kind == 'assign':
            name, _, expr = arg.partition('='); ctx[name.strip()] = evaluate(expr.strip(), ctx)
        elif kind == 'cond':
            for bkind, expr, children in kids:
                if bkind == 'else' or (bkind in ('if', 'elsif') and cond(expr, ctx)) or (bkind == 'unless' and not cond(expr, ctx)):
                    out.append(run(children, ctx)); break
        elif kind == 'for':
            m = re.match(r'(\w+)\s+in\s+(.+?)(?:\s+limit:\s*(\d+))?\s*$', arg)
            var, coll, limit = m.group(1), m.group(2), m.group(3)
            items = evaluate(coll, ctx) or []
            if limit: items = items[:int(limit)]
            for n, item in enumerate(items):
                sub = dict(ctx); sub[var] = item
                sub['forloop'] = {'index': n + 1, 'index0': n, 'first': n == 0, 'last': n == len(items) - 1, 'length': len(items)}
                out.append(run(kids, sub))
        elif kind == 'include':
            name, _, rest = arg.partition(' ')
            params = {}
            for k, v in re.findall(r'(\w+)=("[^"]*"|\'[^\']*\'|[^\s]+)', rest):
                params[k] = evaluate(v, ctx)
            sub = dict(ctx); sub['include'] = params
            out.append(run(INCLUDES[name], sub))
    return ''.join(out)

def liquid(text, ctx):
    nodes, _ = parse(TOK.split(text))
    return run(nodes, ctx)

# ---------------- site build ----------------
site = yaml.safe_load(open(os.path.join(REPO, '_config.yml')))
excl = set(site.get('exclude', []))
site['time'] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4)))
site['data'] = {}
if os.path.isdir(os.path.join(REPO, '_data')):
    for f in sorted(os.listdir(os.path.join(REPO, '_data'))):
        if f.endswith(('.yml', '.yaml')):
            site['data'][f.rsplit('.', 1)[0]] = yaml.safe_load(open(os.path.join(REPO, '_data', f), encoding='utf-8')) or []
if os.path.isdir(os.path.join(REPO, '_includes')):
    for f in os.listdir(os.path.join(REPO, '_includes')):
        INCLUDES[f] = parse(TOK.split(open(os.path.join(REPO, '_includes', f), encoding='utf-8').read()))[0]
layouts = {}
for f in os.listdir(os.path.join(REPO, '_layouts')):
    fm, body = split_fm(open(os.path.join(REPO, '_layouts', f), encoding='utf-8').read())
    layouts[f.rsplit('.', 1)[0]] = (fm or {}, body)

post_pattern = site.get('permalink', '/:year/:month/:day/:title/')
posts = []
pdir = os.path.join(REPO, '_posts')
for f in sorted(os.listdir(pdir)) if os.path.isdir(pdir) else []:
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})-(.+)\.md$', f)
    if not m: continue
    fm, body = split_fm(open(os.path.join(pdir, f), encoding='utf-8').read())
    d = datetime.datetime(int(m[1]), int(m[2]), int(m[3]), tzinfo=datetime.timezone(datetime.timedelta(hours=-4)))
    url = post_pattern.replace(':title', m[4]).replace(':year', m[1]).replace(':month', m[2]).replace(':day', m[3])
    fm.update(date=d, url=url, _body=body, _md=True, _src='_posts/' + f)
    posts.append(fm)
posts.sort(key=lambda p: p['date'], reverse=True)

pages, raw = [], []
skip_dirs = {'_layouts', '_posts', '_includes', '_data', '.git', '_site', 'videos', 'node_modules'}
for root, dirs, files in os.walk(REPO):
    relroot = os.path.relpath(root, REPO)
    dirs[:] = [d for d in dirs if d not in skip_dirs and os.path.normpath(os.path.join(relroot, d)) not in excl]
    for f in files:
        p = os.path.join(root, f); rel = os.path.relpath(p, REPO)
        if rel in excl or rel == '_config.yml' or f.startswith('.'): continue
        try: text = open(p, encoding='utf-8').read()
        except UnicodeDecodeError: raw.append(rel); continue
        fm, body = split_fm(text)
        if fm is None: raw.append(rel); continue
        url = fm.get('permalink') or '/' + rel.replace('index.html', '').replace('.md', '.html')
        fm.update(url=url, _body=body, _md=rel.endswith('.md'), _src=rel)
        pages.append(fm)

site.update(posts=posts, pages=pages)

def render(doc):
    ctx = {'site': site, 'page': doc}
    content = liquid(doc['_body'], ctx)
    if doc['_md']: content = md(content)
    lay = doc.get('layout')
    while lay:
        lfm, lbody = layouts[lay]
        ctx = {'site': site, 'page': doc, 'content': content, 'layout': lfm}
        content = liquid(lbody, ctx)
        lay = lfm.get('layout')
    return content

def dest(url):
    dst = os.path.join(OUT, url.lstrip('/'))
    if url.endswith('/'): return os.path.join(dst, 'index.html')
    if not os.path.splitext(url)[1]: return dst + '.html'   # Jekyll: "/x" -> x.html
    return dst

if os.path.exists(OUT): shutil.rmtree(OUT)
for rel in raw:
    dst = os.path.join(OUT, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(os.path.join(REPO, rel), dst)
built = []
for doc in posts + pages:
    dst = dest(doc['url'])
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, 'w', encoding='utf-8').write(render(doc))
    built.append((doc['_src'], doc['url']))
for src, url in built: print('built  %-70s -> %s' % (src, url))
print('raw    %d files copied as-is (incl. %s)' % (len(raw), ', '.join(r for r in raw if r.endswith('.html'))))
