#!/usr/bin/env python3
"""Home hero photo: makes the images derived from it and checks that they are current.
  hero_art.py <repo>                 write the derived images next to the photo named in _data/home_hero.yml
  hero_art.py <repo> --check         exit 1 if the photo, the numbers in _data/home_hero.yml or a derived image is out of step
  hero_art.py <repo> --import <file> copy a new photo in as the hero photo (JPEG, 2000 px wide at most, metadata
                                     stripped) and print the width and height to put in _data/home_hero.yml

The hero photo is a studio shot: the dog on a plain white background. The dog itself is never retouched.
Derived from it:
  -cut.webp  the dog with the white background removed, so it can stand on the site's blue (800 px wide).
             Background = near-white pixels joined to the photo's border; the dog's outline (a few pixels deep)
             gets partial transparency by how white it is, and takes the fur colour beside it so no pale rim shows.
  -og.jpg    1200 x 630 card for link previews (og:image): the top of the photo, as supplied, centred on white
Needs Pillow and numpy.
"""
import io, os, sys, yaml
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps, ImageStat

WHITE = 240     # a pixel whose red, green and blue are all at least this is "white"
EDGE = 5        # depth of the outline that gets partial transparency, in photo pixels
OFFSET, RANGE = 10, 52   # outline transparency: (255 - darkest channel - OFFSET) / RANGE, held between 0 and 1
BLUR = 6        # how far the fur colour is carried outward into the outline, in photo pixels
CUT = 800       # width of the cut-out in pixels (it is shown at most about 320 px wide, so this covers 2x screens)

def load(repo):
    d = yaml.safe_load(open(os.path.join(repo, '_data', 'home_hero.yml'), encoding='utf-8'))
    d['_path'] = os.path.join(repo, d['photo'].lstrip('/'))
    return d

def derived(d):
    p = d['_path']
    return {'cut': p[:-4] + '-cut.webp', 'og': p[:-4] + '-og.jpg'}

def background(im):
    """True where the photo is background: near-white and joined to the border."""
    mn = np.asarray(im, dtype=np.int16).min(axis=2)
    cand = ImageOps.expand(Image.fromarray(((mn >= WHITE) * 255).astype(np.uint8)), 1, 255)
    ImageDraw.floodfill(cand, (0, 0), 128)
    return np.asarray(cand)[1:-1, 1:-1] == 128

def cutout(im):
    a = np.asarray(im, dtype=np.float32); mn = a.min(axis=2)
    bg = background(im)
    mask = lambda m: Image.fromarray((m * 255).astype(np.uint8))
    inner = np.asarray(mask(~bg).filter(ImageFilter.MinFilter(2 * EDGE + 1))) > 0   # more than EDGE px inside the outline
    band = ~bg & ~inner
    # the fur colour beside each outline pixel: the inside of the dog, blurred outward
    den = np.asarray(mask(inner).filter(ImageFilter.GaussianBlur(BLUR)), dtype=np.float32) / 255
    num = np.asarray(Image.fromarray((a * inner[..., None]).astype(np.uint8)).filter(ImageFilter.GaussianBlur(BLUR)), dtype=np.float32)
    near = den > 0.03
    fur = num / np.maximum(den, 0.03)[..., None]
    alpha = inner.astype(np.float32)
    alpha[band] = np.clip((255 - mn[band] - OFFSET) / RANGE, 0, 1)
    # outline colour: the white taken back out, pulled to the fur colour as it gets more transparent, never paler than the fur
    clean = np.clip((a - (1 - alpha)[..., None] * 255) / np.maximum(alpha, 0.05)[..., None], 0, 255)
    mixed = np.minimum(clean * alpha[..., None] + fur * (1 - alpha)[..., None], fur + 18)
    out = a.copy()
    out[band & near] = mixed[band & near]
    out[band & ~near] = clean[band & ~near]      # stray hairs too far from the body to borrow a colour
    rgba = Image.fromarray(np.dstack([out, alpha * 255]).astype(np.uint8), 'RGBA')
    return rgba.convert('RGBa').resize((CUT, round(CUT * im.height / im.width)), Image.LANCZOS).convert('RGBA')

def og(d, im):
    """The rows between og_top and og_bottom, 630 px tall, centred on a 1200 x 630 card of the photo's own white."""
    part = im.crop((0, round(d['og_top'] * im.height), im.width, round(d['og_bottom'] * im.height)))
    part = part.resize((round(part.width * 630 / part.height), 630), Image.LANCZOS)
    card = Image.new('RGB', (1200, 630), im.getpixel((2, 2)))
    card.paste(part, ((1200 - part.width) // 2, 0))
    return card

def build(d):
    im = Image.open(d['_path']).convert('RGB')
    cut, ogb = io.BytesIO(), io.BytesIO()
    cutout(im).save(cut, 'WEBP', quality=90, method=6, alpha_quality=100)
    og(d, im).save(ogb, 'JPEG', quality=84, optimize=True, progressive=True)
    return im, {'cut': cut.getvalue(), 'og': ogb.getvalue()}

def problems(repo):
    """Everything that is out of step, as a list of sentences (empty when all is current)."""
    d = load(repo); out = []
    if not os.path.exists(d['_path']): return [f"{d['photo']} is missing"]
    im = Image.open(d['_path']).convert('RGB')
    if (im.width, im.height) != (d['width'], d['height']):
        out.append(f"_data/home_hero.yml says the photo is {d['width']} x {d['height']}; the file is {im.width} x {im.height}")
    for k in ('head_x', 'head_y', 'head_w', 'fade_bottom', 'og_top', 'og_bottom'):
        if not isinstance(d.get(k), (int, float)) or not 0 <= d[k] <= 1: out.append(f'_data/home_hero.yml: {k} must be a fraction between 0 and 1')
    if not out and not (0 <= d['head_x'] - d['head_w'] / 2 and d['head_x'] + d['head_w'] / 2 <= 1 and d['head_y'] < d['fade_bottom']):
        out.append('_data/home_hero.yml: the head must lie inside the photo and above fade_bottom')
    if not out and not d['og_top'] < d['og_bottom']: out.append('_data/home_hero.yml: og_top must be above og_bottom')
    mn = np.asarray(im, dtype=np.int16).min(axis=2)
    if min(np.median(mn[:4]), np.median(mn[:, :4]), np.median(mn[:, -4:])) < WHITE:
        out.append('the photo does not have a plain white background along its top and sides: tools/hero_art.py can only cut out a studio photo on white')
    if out: return out
    _, want = build(d)
    for k, path in derived(d).items():
        rel = os.path.relpath(path, repo)
        if not os.path.exists(path): out.append(f'{rel} is missing: run tools/hero_art.py'); continue
        # compared as displayed (colour times transparency), so invisible pixels cannot differ
        have, made = (Image.open(x).convert('RGBA').convert('RGBa') for x in (path, io.BytesIO(want[k])))
        if have.size != made.size or sum(ImageStat.Stat(ImageChops.difference(have, made)).mean) / 4 > 3:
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
    im.save(d['_path'], 'JPEG', quality=90, optimize=True, progressive=True)
    print(f"wrote {d['photo']}: set width: {im.width} and height: {im.height} in _data/home_hero.yml, then the head numbers "
          'for this photo, its source and license, and run tools/hero_art.py')

if __name__ == '__main__':
    repo = sys.argv[1]
    if '--import' in sys.argv: do_import(repo, sys.argv[sys.argv.index('--import') + 1])
    elif '--check' in sys.argv:
        p = problems(repo)
        if p: print('STALE'); [print(' - ' + x) for x in p]; sys.exit(1)
        print('OK: hero photo, numbers and derived images agree')
    else: write(repo)
