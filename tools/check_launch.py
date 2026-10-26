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
cname = os.path.join(REPO, 'CNAME')
need(os.path.exists(cname) and open(cname).read().strip() == 'www.dogtrainingpinehurst.com',
     'CNAME: www.dogtrainingpinehurst.com (GitHub writes it when the custom domain is set at cutover)')
if cfg.get('video_url'):
    need(os.path.exists(os.path.join(REPO, cfg['video_url'].lstrip('/'))), 'video_url points at a file that is not in the repo')

gal = yaml.safe_load(open(os.path.join(REPO, '_data', 'gallery.yml'))) or []
if not gal: print('note: _data/gallery.yml is empty; /gallery shows a short text page until Darren adds photos')
if fails:
    print('NOT READY TO LAUNCH (%d open)' % len(fails)); [print(' - ' + f) for f in fails]; sys.exit(1)
print('READY: launch gate passes')
