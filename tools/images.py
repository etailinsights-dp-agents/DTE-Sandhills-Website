#!/usr/bin/env python3
"""Photo pipeline, driven by tools/image_map.yml.
  images.py placeholders <repo>          create a marked placeholder for every missing photo
  images.py urls <repo>                  print the Hibu download list (one URL per line, video last)
  images.py import <repo> <download_dir> convert each downloaded Hibu file to the repo path:
                                         JPEG, max 1920 px wide, quality 82, metadata stripped
  images.py status <repo>                list which photos are real and which are still placeholders
Every photo also gets an 800 px wide "-card" copy, used by cards, related links and phone-size heroes.
Entries without a hibu file (the home hero) are not Hibu photos: urls and import skip them.
Placeholders carry the JPEG comment MARKER; tools/check_launch.py fails while any remains."""
import io, os, sys, yaml
from PIL import Image, ImageDraw

MARKER = b'DTE-PLACEHOLDER'

def load(repo):
    return yaml.safe_load(open(os.path.join(repo, 'tools', 'image_map.yml'), encoding='utf-8'))

def is_placeholder(path):
    with open(path, 'rb') as f: return MARKER in f.read(4096)

def card_path(dst):
    return dst[:-4] + '-card.jpg'

def card_bytes(im):
    c = im.resize((800, round(im.height * 800 / im.width)), Image.LANCZOS) if im.width > 800 else im
    b = io.BytesIO(); c.save(b, 'JPEG', quality=80, optimize=True, progressive=True); return b.getvalue()

def save_card(im, dst):
    open(card_path(dst), 'wb').write(card_bytes(im))

def placeholders(repo):
    m = load(repo); made = 0
    for e in m['images']:
        dst = os.path.join(repo, e['repo'])
        if os.path.exists(dst): continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        im = Image.new('RGB', (1200, 900), (171, 186, 201))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 1199, 899], outline=(7, 98, 171), width=12)
        label = 'PLACEHOLDER  ' + os.path.basename(e['repo'])
        d.text((60, 420), label, fill=(7, 40, 80))
        buf = io.BytesIO(); im.save(buf, 'JPEG', quality=60, comment=MARKER)
        open(dst, 'wb').write(buf.getvalue()); made += 1
        open(card_path(dst), 'wb').write(buf.getvalue())
    print(f'placeholders created: {made}')

def urls(repo):
    m = load(repo)
    for e in m['images']:
        if e.get('hibu'): print(m['base'] + e['hibu'])
    print(m['video']['url'])

def do_import(repo, src):
    m = load(repo); done, missing = 0, []
    for e in m['images']:
        if not e.get('hibu'): continue   # not a Hibu photo (the home hero: _data/home_hero.yml)
        cand = os.path.join(src, e['hibu'])
        if not os.path.exists(cand): missing.append(e['hibu']); continue
        im = Image.open(cand)
        if im.mode in ('RGBA', 'LA', 'P'):
            im = im.convert('RGBA'); bg = Image.new('RGB', im.size, (255, 255, 255)); bg.paste(im, mask=im.split()[-1]); im = bg
        else: im = im.convert('RGB')
        if im.width > 1920: im = im.resize((1920, round(im.height * 1920 / im.width)), Image.LANCZOS)
        dst = os.path.join(repo, e['repo']); os.makedirs(os.path.dirname(dst), exist_ok=True)
        im.save(dst, 'JPEG', quality=82, optimize=True, progressive=True); done += 1
        save_card(im, dst)
    v = os.path.join(src, os.path.basename(m['video']['url']))
    if os.path.exists(v):
        dst = os.path.join(repo, m['video']['repo']); os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, 'wb').write(open(v, 'rb').read()); print('video imported ->', m['video']['repo'])
    print(f'imported {done}; missing {len(missing)}'); [print('  missing', x) for x in missing]

def status(repo):
    m = load(repo)
    for e in m['images']:
        p = os.path.join(repo, e['repo'])
        print(('MISSING     ' if not os.path.exists(p) else 'PLACEHOLDER ' if is_placeholder(p) else 'real        ') + e['repo'])

if __name__ == '__main__':
    cmd, repo = sys.argv[1], sys.argv[2]
    {'placeholders': lambda: placeholders(repo), 'urls': lambda: urls(repo), 'status': lambda: status(repo),
     'import': lambda: do_import(repo, sys.argv[3])}[cmd]()
