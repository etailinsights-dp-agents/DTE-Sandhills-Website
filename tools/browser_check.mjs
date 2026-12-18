// Browser checks for the built Sandhills site, served by tools/pages_server.py on 127.0.0.1:8765.
// Usage: node browser_check.mjs <site_dir> <shots_dir> [--form]
//   default: every page at 393x659, 320x568 and 1280x800: HTTP 200, no JS errors, no sideways scroll,
//            every image loads; the Google rating (when set in _config.yml) shows in the header above the
//            fold; mobile menu and submenus open; desktop dropdowns open and Escape closes;
//            hero phone button above the fold on a 393x659 phone and at 1280x800; at 1280x800 the hero
//            headline's capital letters sit level with the top edge of the form card; old Hibu URLs
//            redirect with the query string kept; unknown URLs get the 404 page. On a hero with a subject
//            photo (.hero--art, the home page): the photo shows at every size, nothing is drawn over the
//            dog's face, the face is on screen and above the fold, the headline is set in the heading font,
//            and the phone button stays above the fold even on a 320x568 phone. Writes phone and desktop
//            screenshots. The Pipedrive form is replaced by a stand-in as tall as the real one (the live
//            form measured about 775px at desktop width), so the hero is laid out the way visitors see it.
//   --form:  run against a build whose pipedrive_form_url is set; proves the attribution script hands
//            gclid, UTMs and landing_url to the form on a service page, the contact page and the schedule page.
// Set the Playwright import below to your global modules path if it differs (npm root -g).
import { chromium } from '/home/claude/.npm-global/lib/node_modules/playwright/index.mjs';
import fs from 'fs';
import path from 'path';
const [SITE, SHOTS, MODE] = process.argv.slice(2);
const BASE = 'http://127.0.0.1:8765';
// The header rating as the built home page states it, e.g. "12 Google reviews" (null when the rating is switched off)
const RATING = (fs.readFileSync(path.join(SITE, 'index.html'), 'utf8').match(/class="rating__count">([^<]+)</) || [])[1] || null;
const fails = [], out = [];
const ok = (c, m) => { if (!c) fails.push(m); };
// Stand-in for Pipedrive's loader: an empty iframe the height of the real form in each form slot.
const FORM_STANDIN = `document.querySelectorAll('.pipedriveWebForms').forEach(function(d){if(d.querySelector('iframe'))return;
var f=document.createElement('iframe');f.title='form stand-in';f.style.cssText='width:100%;height:775px;border:0;display:block';d.appendChild(f);});`;
const b = await chromium.launch();
const ctx = async (w, h, m) => {
  const c = await b.newContext({ viewport: { width: w, height: h }, isMobile: m, hasTouch: m });
  await c.route(u => !u.href.startsWith(BASE) && !/fonts\.(googleapis|gstatic)/.test(u.href), r => r.abort());
  await c.route('**/webforms.pipedrive.com/f/loader', r => r.fulfill({ contentType: 'application/javascript', body: FORM_STANDIN }));
  return c;
};

if (MODE === '--form') {
  for (const p of ['/puppy-training', '/contact', '/schedule-free-assessment']) {
    const c = await ctx(393, 659, true); const pg = await c.newPage();
    await pg.goto(BASE + p + '?gclid=G123&utm_source=google&utm_medium=cpc&utm_campaign=sandhills', { waitUntil: 'domcontentloaded' });
    const s = await pg.evaluate(() => ({ gclid: window.gclid, src: window.utm_source, camp: window.utm_campaign, lu: window.landing_url,
      form: document.querySelector('.pipedriveWebForms')?.getAttribute('data-pd-webforms'), fine: !!document.querySelector('.lead-form .fine') }));
    out.push({ page: p, ...s });
    ok(s.gclid === 'G123' && s.src === 'google' && s.camp === 'sandhills', `${p}: ad params not exposed to the form`);
    ok(s.lu && s.lu.includes('gclid=G123') && s.lu.includes(p), `${p}: landing_url wrong`);
    ok(s.form && s.form.includes('gclid=G123'), `${p}: form URL lacks the query string`);
    ok(s.fine, `${p}: SMS consent text missing`);
    await c.close();
  }
} else {
  const pages = fs.readdirSync(SITE).filter(f => f.endsWith('.html') && f !== '404.html')
    .map(f => f === 'index.html' ? '/' : '/' + f.slice(0, -5))
    .filter(p => !['/request-call-back-form', '/hibu-video-splash', '/hibu-eng-menu'].includes(p)).sort();
  const heroPages = ['/', ...fs.readdirSync(SITE).filter(f => f.endsWith('.html')).map(f => '/' + f.slice(0, -5))
    .filter(p => /class="hero[ "]/.test(fs.readFileSync(path.join(SITE, p.slice(1) + '.html'), 'utf8')))];
  for (const p of pages) {
    const row = { page: p };
    for (const [w, h, m] of [[393, 659, true], [320, 568, true], [1280, 800, false]]) {
      const c = await ctx(w, h, m); const pg = await c.newPage(); const errs = [];
      pg.on('pageerror', e => errs.push(e.message));
      const r = await pg.goto(BASE + p, { waitUntil: 'load' });
      ok(r.status() === 200, `${p} ${w}: status ${r.status()}`);
      await pg.evaluate(() => document.fonts.ready);
      const g = await pg.evaluate(w => ({ ox: document.documentElement.scrollWidth > w }), w);  // vs the device width: phones can widen their layout viewport to fit overflow
      ok(!g.ox, `${p} ${w}: sideways scroll`);
      // load lazy images, then check every image decoded
      await pg.evaluate(async () => { document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager'); await new Promise(r => setTimeout(r, 300)); });
      const broken = await pg.evaluate(() => [...document.images].filter(i => !(i.complete && i.naturalWidth > 0)).map(i => i.getAttribute('src')));
      ok(!broken.length, `${p} ${w}: images not loading ${broken.join(', ')}`);
      if (RATING) {  // Google rating in the header: on every page, visible without scrolling, with the configured numbers
        const rt = pg.locator('.site-header .rating'), bb = await rt.boundingBox().catch(() => null);
        ok(bb && bb.y >= 0 && bb.y + bb.height <= h && bb.x >= 0 && bb.x + bb.width <= w, `${p} ${w}: Google rating not visible above the fold`);
        ok(bb && (await rt.innerText()).replace(/\s+/g, ' ').includes(RATING), `${p} ${w}: Google rating does not read "${RATING}"`);
      }
      // Hero with a subject photo: the dog's face (the middle of its head, from _data/home_hero.yml) stays clear
      const art = await pg.evaluate(() => { const sec = document.querySelector('.hero--art'); if (!sec) return null;
        const r = sec.querySelector('.hero__art').getBoundingClientRect(), cs = getComputedStyle(sec), v = n => parseFloat(cs.getPropertyValue(n));
        const phone = sec.querySelector('.hero__phone').getBoundingClientRect().bottom, h1 = sec.querySelector('h1');
        const font = [getComputedStyle(h1).fontFamily, getComputedStyle(document.documentElement).getPropertyValue('--head')].map(x => x.replace(/["'\s]/g, ''));
        if (!r.width) return { hidden: true, phone, font, over: [] };
        const cx = r.left + v('--hx') * r.width, cy = r.top + v('--hy') * r.height, hw = v('--hw') * r.width;
        const face = { l: cx - hw * .4, r: cx + hw * .4, t: cy - hw * .35, b: cy + hw * .35 };
        const lines = e => { const g = document.createRange(); g.selectNodeContents(e); return [...g.getClientRects()].filter(x => x.width > 2); };
        const boxes = [...sec.querySelectorAll('h1, .hero__sub, .hero__claims li')].flatMap(e => lines(e).map(x => [e.tagName.toLowerCase(), x]))
          .concat([['phone button', sec.querySelector('.hero__phone').getBoundingClientRect()], ['form', sec.querySelector('.hero__form').getBoundingClientRect()]]);
        return { face, phone, font, over: [...new Set(boxes.filter(([, x]) => x.left < face.r && face.l < x.right && x.top < face.b && face.t < x.bottom).map(([n]) => n))] }; });
      if (art) {
        ok(art.font[0] === art.font[1], `${p} ${w}: hero headline is set in ${art.font[0]}, not the heading font`);
        if (w === 320) ok(art.phone <= h, `${p}: hero phone button below the fold on 320x568 (${Math.round(art.phone)})`);
        ok(!art.hidden, `${p} ${w}: the hero photo is not shown`);
        if (!art.hidden) {
          ok(!art.over.length, `${p} ${w}: the dog's face is covered by the ${art.over.join(', ')}`);
          ok(art.face.l >= 0 && art.face.r <= w, `${p} ${w}: the dog's face runs off the side of the screen`);
          ok(art.face.b <= h, `${p} ${w}: the dog's face is below the fold (${Math.round(art.face.b)})`);
          row['face_' + w] = art.over.length ? 'covered' : 'clear';
        }
      }
      if (w === 393) {
        if (heroPages.includes(p)) {
          const bb = await pg.locator('.hero__phone').boundingBox();
          row.hero_phone_bottom = Math.round(bb.y + bb.height);
          ok(bb.y + bb.height <= h, `${p}: hero phone button below the fold on 393x659 (${Math.round(bb.y + bb.height)})`);
        }
        await pg.screenshot({ path: `${SHOTS}/${p === '/' ? 'home' : p.slice(1)}-phone.png` });
        await pg.locator('#burger').click({ timeout: 3000 });
        ok(await pg.locator('#nav').isVisible(), `${p}: mobile menu does not open`);
        await pg.locator('.nav__toggle', { hasText: 'Dog Training Services' }).click({ timeout: 3000 })
          .catch(() => fails.push(`${p}: mobile submenu toggle not reachable`));
        ok(await pg.locator('.nav__sub').first().isVisible(), `${p}: mobile submenu does not open`);
      }
      if (w === 1280) {
        if (heroPages.includes(p)) {
          // top of the headline's capital letters vs top edge of the form card (Darren, Dec 18 2026: "level")
          const a = await pg.evaluate(() => { const h1 = document.querySelector('.hero h1'), cs = getComputedStyle(h1), r = h1.getBoundingClientRect();
            const cv = document.createElement('canvas').getContext('2d'); cv.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
            const m = cv.measureText('H'), box = m.fontBoundingBoxAscent + m.fontBoundingBoxDescent;
            return { cap: r.top + (parseFloat(cs.lineHeight) - box) / 2 + m.fontBoundingBoxAscent - m.actualBoundingBoxAscent,
                     card: document.querySelector('.hero__form').getBoundingClientRect().top, phone: document.querySelector('.hero__phone').getBoundingClientRect().bottom }; });
          row.hero_cap_vs_card = +(a.cap - a.card).toFixed(1);
          ok(Math.abs(a.cap - a.card) <= 3, `${p}: hero headline is not level with the top of the form card (off by ${row.hero_cap_vs_card}px)`);
          ok(a.phone <= h, `${p}: hero phone button below the fold at 1280x800 (${Math.round(a.phone)})`);
        }
        await pg.screenshot({ path: `${SHOTS}/${p === '/' ? 'home' : p.slice(1)}-desktop.png` });
        await pg.locator('.nav__toggle', { hasText: 'Dog Training Services' }).click({ timeout: 3000 })
          .catch(() => fails.push(`${p}: desktop dropdown toggle not reachable`));
        ok(await pg.locator('.nav__sub').first().isVisible(), `${p}: desktop dropdown does not open on click`);
        await pg.keyboard.press('Escape');
        ok(!(await pg.locator('.nav__sub').first().isVisible()), `${p}: Escape does not close the dropdown`);
      }
      ok(!errs.length, `${p} ${w}: JS error ${errs.join(' | ')}`);
      row[w] = errs.length ? 'error' : 'ok';
      await c.close();
    }
    out.push(row);
  }
  // Old Hibu URLs: redirect, keep the query string (ad clicks keep their gclid)
  for (const [from, to] of [['/request-call-back-form', '/schedule-free-assessment'], ['/hibu-video-splash', '/'], ['/hibu-eng-menu', '/contact']]) {
    const c = await ctx(393, 659, true); const pg = await c.newPage();
    await pg.goto(BASE + from + '?gclid=R1', { waitUntil: 'load' });
    await pg.waitForURL(u => new URL(u).pathname === to, { timeout: 5000 }).catch(() => {});
    const u = new URL(pg.url());
    ok(u.pathname === to && u.search === '?gclid=R1', `${from}: landed on ${u.pathname}${u.search}, want ${to}?gclid=R1`);
    out.push({ redirect: from, landed: u.pathname + u.search });
    await c.close();
  }
  // Unknown URL -> custom 404
  { const c = await ctx(1280, 800, false); const pg = await c.newPage();
    const r = await pg.goto(BASE + '/no-such-page', { waitUntil: 'load' });
    ok(r.status() === 404 && (await pg.locator('h1').textContent()).includes('Page Not Found'), '404 page not served');
    await c.close(); }
}
await b.close();
console.log(JSON.stringify(out, null, 1));
if (fails.length) { console.log('FAIL (' + fails.length + ')'); fails.forEach(f => console.log(' - ' + f)); process.exit(1); }
console.log(MODE === '--form' ? 'PASS: form attribution on 3 pages' : `PASS: browser checks`);
