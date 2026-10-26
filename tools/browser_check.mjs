// Browser checks for the built Sandhills site, served by tools/pages_server.py on 127.0.0.1:8765.
// Usage: node browser_check.mjs <site_dir> <shots_dir> [--form]
//   default: every page at 393x659, 320x568 and 1280x800: HTTP 200, no JS errors, no sideways scroll,
//            every image loads; mobile menu and submenus open; desktop dropdowns open and Escape closes;
//            hero phone button above the fold on a 393x659 phone; old Hibu URLs redirect with the query
//            string kept; unknown URLs get the 404 page. Writes phone and desktop screenshots.
//   --form:  run against a build whose pipedrive_form_url is set; proves the attribution script hands
//            gclid, UTMs and landing_url to the form on a service page, the contact page and the schedule page.
// Set the Playwright import below to your global modules path if it differs (npm root -g).
import { chromium } from '/home/claude/.npm-global/lib/node_modules/playwright/index.mjs';
import fs from 'fs';
import path from 'path';
const [SITE, SHOTS, MODE] = process.argv.slice(2);
const BASE = 'http://127.0.0.1:8765';
const fails = [], out = [];
const ok = (c, m) => { if (!c) fails.push(m); };
const b = await chromium.launch();
const ctx = async (w, h, m) => {
  const c = await b.newContext({ viewport: { width: w, height: h }, isMobile: m, hasTouch: m });
  await c.route(u => !u.href.startsWith(BASE) && !/fonts\.(googleapis|gstatic)/.test(u.href), r => r.abort());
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
    .filter(p => fs.readFileSync(path.join(SITE, p.slice(1) + '.html'), 'utf8').includes('class="hero"'))];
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
