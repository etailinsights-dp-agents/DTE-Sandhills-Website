#!/usr/bin/env python3
"""Launch gate. Usage: check_launch.py <repo>
Fails until everything the site needs to go live on www.dogtrainingpinehurst.com is in place.
Run it before the DNS cutover; every FAIL line is an open item. Structure, not a checklist in prose."""
import os, re, sys, yaml
sys.path.insert(0, os.path.dirname(__file__))
from images import load, is_placeholder

REPO = sys.argv[1]
cfg = yaml.safe_load(open(os.path.join(REPO, '_config.yml')))
fails = []
def need(ok, msg):
    if not ok: fails.append(msg)

need(cfg.get('staging') is False, 'staging: set false at cutover (it puts noindex on every page)')
need(re.fullmatch(r'GTM-[A-Z0-9]{6,9}', cfg.get('gtm_id') or '') and cfg['gtm_id'] != 'GTM-W487CGFD',
     "gtm_id: Darren's new GTM container ID (not Hibu's GTM-W487CGFD)")
need(re.match(r'https://webforms\.pipedrive\.com/f/\w+', cfg.get('pipedrive_form_url') or ''),
     'pipedrive_form_url: the Sandhills Pipedrive web form embed URL (after-submit redirect to /typ)')
pu = cfg.get('privacy_url') or ''
need(pu.startswith('https://') or (pu.startswith('/') and os.path.exists(os.path.join(REPO, pu.strip('/') + '.html'))),
     'privacy_url: the privacy policy the footer and SMS consent link to')
need(cfg.get('phone_confirmed') is True, 'phone_confirmed: which number the site shows at launch (main is ' + cfg['phone_display'] + ')')
need(cfg.get('careers_form_url') or cfg.get('careers_email'), 'careers_form_url or careers_email: where job applications go')
m = load(REPO)
ph = [e['repo'] for e in m['images'] if not os.path.exists(os.path.join(REPO, e['repo'])) or is_placeholder(os.path.join(REPO, e['repo']))]
need(not ph, f'{len(ph)} photos still placeholders: run tools/images.py import with the Hibu downloads')
# Home hero photo: where it came from and what allows its use are on record, and the images made from it are current
import hero_art
hero = hero_art.load(REPO)
need(str(hero.get('source') or '').strip() and str(hero.get('license') or '').strip(),
     '_data/home_hero.yml: source and license of the home hero photo (where it came from, and what allows the business to use it)')
for problem in hero_art.problems(REPO): need(False, 'home hero photo: ' + problem)
cname = os.path.join(REPO, 'CNAME')
need(os.path.exists(cname) and open(cname).read().strip() == 'www.dogtrainingpinehurst.com',
     'CNAME: www.dogtrainingpinehurst.com (GitHub writes it when the custom domain is set at cutover)')
if cfg.get('video_url'):
    need(os.path.exists(os.path.join(REPO, cfg['video_url'].lstrip('/'))), 'video_url points at a file that is not in the repo')

# Google rating in the header: typed-in numbers, so they must be well formed and are re-checked on a schedule
if cfg.get('google_rating'):
    import datetime
    need(re.fullmatch(r'[1-4]\.\d|5\.0', str(cfg['google_rating'])), 'google_rating: one decimal between 1.0 and 5.0, as Google shows it')
    need(isinstance(cfg.get('google_review_count'), int) and cfg['google_review_count'] > 0, 'google_review_count: the number of Google reviews')
    need(str(cfg.get('google_profile_url') or '').startswith('https://'), 'google_profile_url: the Google profile the stars link to')
    try:
        age = (datetime.date.today() - datetime.date.fromisoformat(str(cfg.get('google_rating_checked')))).days
        if age > 60: print(f"note: the Google rating ({cfg['google_rating']}, {cfg.get('google_review_count')} reviews) was last checked {age} days ago; "
                           'compare it with the Google Business Profile and update google_rating, google_review_count and google_rating_checked')
    except ValueError: need(False, 'google_rating_checked: the date the rating was read from Google, as YYYY-MM-DD')
gal = yaml.safe_load(open(os.path.join(REPO, '_data', 'gallery.yml'))) or []
if not gal: print('note: _data/gallery.yml is empty; /gallery shows a short text page until Darren adds photos')
if fails:
    print('NOT READY TO LAUNCH (%d open)' % len(fails)); [print(' - ' + f) for f in fails]; sys.exit(1)
print('READY: launch gate passes')
