#!/usr/bin/env python3
"""Home hero photo: makes the images derived from it and checks that they are current.
  hero_art.py <repo>                 write the derived images next to the photo named in _data/home_hero.yml
  hero_art.py <repo> --check         exit 1 if the photo, the numbers in _data/home_hero.yml or a derived image is out of step
  hero_art.py <repo> --import <file> copy a new photo in as the hero photo (JPEG, 2000 px wide at most, metadata
                                     stripped) and print the width and height to put in _data/home_hero.yml

The photo itself is never edited: no cut-out, no retouching, nothing generated. Derived from it:
  -bg.jpg    the backdrop. The hero is wider than any photo, so the space beside the photo is filled with the photo's
             own edge columns (the ones with no dog in them), stretched sideways and blurred. Its rows line up with
             the photo's rows: one photo height of sky above, the photo's rows, one and a quarter below fading
             to `base`. assets/css/site.css places it by the same proportions (TOP and 1 + TOP + BOTTOM here are
             the 1 and 3.25 in the .hero__artbg rule there).
  -card.jpg  800 px wide copy for small screens, like every other photo (tools/images.py)
  -og.jpg    1200 x 630 crop for link previews (og:image)
"""
import io, os, sys, yaml
from PIL import Image, ImageChops, ImageFilter, ImageStat
sys.path.insert(0, os.path.dirname(__file__))
from images import card_path, card_bytes

TOP, BOTTOM = 1.0, 1.25       # backdrop rows above and below the photo, in photo heights
ROWS, COLS = 530, 400         # backdrop resolution: photo rows, and columns across the whole hero
BLEND = (0.49, 0.61)          # where, across the hero, the left-edge colours give way to the right-edge colours:
                              # always behind the photo, whose middle sits at 53 to 56% of the hero on wide screens

def load(repo):
    d = yaml.safe_load(open(os.path.join(repo, '_data', 'home_hero.yml'), encoding='utf-8'))
    d['_path'] = os.path.join(repo, d['photo'].lstrip('/'))
    return d

def derived(d):
    p = d['_path']
    return {'bg': p[:-4] + '-bg.jpg', 'card': card_path(p), 'og': p[:-4] + '-og.jpg'}

def hex_rgb(s):
    s = s.lstrip('#'); return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))

def ramp(size, a, b, vertical=False):
    """8-bit mask: 0 before a, 255 after b (fractions of the width, or of the height when vertical), eased."""
    n = size[1] if vertical else size[0]
    vals = []
    for i in range(n):
        t = min(1.0, max(0.0, (i / max(1, n - 1) - a) / max(1e-6, b - a)))
        vals.append(round(255 * t * t * (3 - 2 * t)))
    line = Image.new('L', (1, n) if vertical else (n, 1)); line.putdata(vals)
    return line.resize(size)

def backdrop(d, im):
    w, h = round(im.width * ROWS / im.height), ROWS
    small = im.resize((w, h), Image.LANCZOS)
    left = small.crop((0, 0, max(2, round(d['clear_left'] * w)), h)).resize((COLS, h), Image.BICUBIC)
    right = small.crop((min(w - 2, round(d['clear_right'] * w)), 0, w, h)).resize((COLS, h), Image.BICUBIC)
    mid = Image.composite(right, left, ramp((COLS, h), *BLEND))
    edge = max(2, round(0.03 * h))
    top = mid.crop((0, 0, COLS, edge)).resize((COLS, 1), Image.BOX).resize((COLS, round(TOP * h)))
    bot = mid.crop((0, h - edge, COLS, h)).resize((COLS, 1), Image.BOX).resize((COLS, round(BOTTOM * h)))
    bot = Image.composite(Image.new('RGB', bot.size, hex_rgb(d['base'])), bot, ramp(bot.size, 0.0, 0.6, vertical=True))
    out = Image.new('RGB', (COLS, top.height + h + bot.height))
    out.paste(top, (0, 0)); out.paste(mid, (0, top.height)); out.paste(bot, (0, top.height + h))
    # blur with the edges held: pad by repeating the border, blur, crop back
    pad = 40
    big = Image.new('RGB', (out.width + 2 * pad, out.height + 2 * pad))
    big.paste(out.resize(big.size, Image.NEAREST)); big.paste(out, (pad, pad))
    for x0, box in ((0, (0, 0, 1, out.height)), (pad + out.width, (out.width - 1, 0, out.width, out.height))):
        big.paste(out.crop(box).resize((pad, out.height)), (x0, pad))
    for y0, box in ((0, (0, 0, out.width, 1)), (pad + out.height, (0, out.height - 1, out.width, out.height))):
        big.paste(out.crop(box).resize((out.width, pad)), (pad, y0))
    return big.filter(ImageFilter.GaussianBlur(10)).crop((pad, pad, pad + out.width, pad + out.height))

def og(d, im):
    ch = round(im.width * 630 / 1200)
    y = min(max(0, round(d['og_top'] * im.height)), im.height - ch)
    return im.crop((0, y, im.width, y + ch)).resize((1200, 630), Image.LANCZOS)

def encoded(im, quality):
    b = io.BytesIO(); im.save(b, 'JPEG', quality=quality, optimize=True, progressive=True); return b.getvalue()

def build(d):
    im = Image.open(d['_path']).convert('RGB')
    return im, {'bg': encoded(backdrop(d, im), 86), 'card': card_bytes(im), 'og': encoded(og(d, im), 84)}

def problems(repo):
    """Everything that is out of step, as a list of sentences (empty when all is current)."""
    d = load(repo); out = []
    if not os.path.exists(d['_path']): return [f"{d['photo']} is missing"]
    im, want = build(d)
    if (im.width, im.height) != (d['width'], d['height']):
        out.append(f"_data/home_hero.yml says the photo is {d['width']} x {d['height']}; the file is {im.width} x {im.height}")
    for k in ('head_x', 'head_y', 'head_w', 'clear_left', 'clear_right', 'clear_top', 'clear_bottom', 'og_top'):
        if not isinstance(d.get(k), (int, float)) or not 0 <= d[k] <= 1: out.append(f'_data/home_hero.yml: {k} must be a fraction between 0 and 1')
    if not out and not (d['clear_left'] <= d['head_x'] - d['head_w'] / 2 + 0.05 and d['head_x'] + d['head_w'] / 2 <= d['clear_right'] + 0.05 and d['clear_top'] < d['head_y'] < d['clear_bottom']):
        out.append('_data/home_hero.yml: the head must lie inside the clear_ edges of the dog')
    for k, path in derived(d).items():
        rel = os.path.relpath(path, repo)
        if not os.path.exists(path): out.append(f'{rel} is missing: run tools/hero_art.py'); continue
        have, made = Image.open(path).convert('RGB'), Image.open(io.BytesIO(want[k])).convert('RGB')
        if have.size != made.size or sum(ImageStat.Stat(ImageChops.difference(have, made)).mean) / 3 > 3:
            out.append(f'{rel} was not made from the current photo and numbers: run tools/hero_art.py')
    return out

def write(repo):
    d = load(repo); _, want = build(d)
    for k, path in derived(d).items():
        open(path, 'wb').write(want[k]); print(f'wrote {os.path.relpath(path, repo)} ({len(want[k]) // 1024} KB)')

def do_import(repo, src):
    d = load(repo); im = Image.open(src)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA'); bg = Image.new('RGB', im.size, (255, 255, 255)); bg.paste(im, mask=im.split()[-1]); im = bg
    else: im = im.convert('RGB')
    if im.width > 2000: im = im.resize((2000, round(im.height * 2000 / im.width)), Image.LANCZOS)
    im.save(d['_path'], 'JPEG', quality=86, optimize=True, progressive=True)
    print(f"wrote {d['photo']}: set width: {im.width} and height: {im.height} in _data/home_hero.yml, then the head and clear_ "
          'numbers for this photo, its source and license, and run tools/hero_art.py')

if __name__ == '__main__':
    repo = sys.argv[1]
    if '--import' in sys.argv: do_import(repo, sys.argv[sys.argv.index('--import') + 1])
    elif '--check' in sys.argv:
        p = problems(repo)
        if p: print('STALE'); [print(' - ' + x) for x in p]; sys.exit(1)
        print('OK: hero photo, numbers and derived images agree')
    else: write(repo)
