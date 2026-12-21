// Screenshots of every screen, desktop (1440 px) and mobile (390 px), and a check that no request leaves the site's origin.
// Usage: node scripts/shots.mjs <base url, e.g. http://127.0.0.1:8080/favoris-travaux/> <output dir> [prefix] [only]
// `only`: comma separated screen numbers to take (e.g. "1,6,7"), all by default.
import { chromium } from 'playwright';
import { existsSync, mkdirSync, readdirSync, readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { homedir } from 'node:os';

const here = dirname(fileURLToPath(import.meta.url));
const [base, outDir, prefix = '', only = ''] = process.argv.slice(2);
const wanted = new Set(only.split(',').filter(Boolean));
if (!base || !outDir) {
  console.error('usage: node scripts/shots.mjs <base url> <output dir> [prefix]');
  process.exit(1);
}
mkdirSync(outDir, { recursive: true });

// Use whichever Chromium build is present locally.
const candidates = [chromium.executablePath(), `${homedir()}/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome`, '/usr/bin/google-chrome'];
const executablePath = candidates.find((p) => existsSync(p));

const index = JSON.parse(readFileSync(resolve(here, '../public/data/tenders.json'), 'utf8'));
const meta = JSON.parse(readFileSync(resolve(here, '../public/data/meta.json'), 'utf8'));
const bigDept = meta.departments[0].code;
const many = index.filter((t) => t.lots >= 16).sort((a, b) => b.lots - a.lots)[0];
const origin = new URL(base).origin;

// Firm pages: the biggest firm, a hidden one, one with no open lot (and competitors), an unknown SIREN.
const firms = JSON.parse(readFileSync(resolve(here, '../public/data/firms.json'), 'utf8')).rows;
const bigFirm = firms[0][0];
const firmDir = resolve(here, '../public/data/firm');
let hiddenFirm = null;
let noOpenFirm = null;
for (const name of readdirSync(firmDir)) {
  const f = JSON.parse(readFileSync(resolve(firmDir, name), 'utf8'));
  if (f.hidden && !hiddenFirm) hiddenFirm = f.siren;
  if (!f.hidden && f.open.lots.length === 0 && f.competitors.length > 0 && f.profile.wins >= 20 && !noOpenFirm) noOpenFirm = f.siren;
  if (hiddenFirm && noOpenFirm) break;
}
// A word of the biggest firm's name, to type in the search.
const searchWord = (firms.find((r) => r[1].split(' ').length > 1)?.[1] ?? 'TRAVAUX').split(' ')[0].toLowerCase().slice(0, 4);

const browser = await chromium.launch({ executablePath });
const foreign = new Set();
const errors = [];

async function shoot(name, viewport, mobile, run) {
  if (wanted.size && !wanted.has(name.split('-')[0])) return null;
  const ctx = await browser.newContext({ viewport, deviceScaleFactor: mobile ? 2 : 1, isMobile: mobile, hasTouch: mobile, locale: 'fr-FR' });
  const page = await ctx.newPage();
  page.on('request', (r) => {
    if (!r.url().startsWith(origin) && !r.url().startsWith('data:')) foreign.add(r.url());
  });
  page.on('pageerror', (e) => errors.push(`${name}: ${e.message}`));
  page.on('console', (m) => m.type() === 'error' && errors.push(`${name}: ${m.text()}`));
  await run(page);
  // A sticky banner repeats in the middle of full-page captures: pin it for the screenshot only.
  await page.addStyleTag({ content: '.sample-banner{position:static!important}' });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(400);
  const file = resolve(outDir, `${prefix}${name}-${mobile ? 'mobile' : 'desktop'}.png`);
  await page.screenshot({ path: file, fullPage: true });
  await ctx.close();
  return file;
}

const go = async (page, hash, reload = true) => {
  await page.goto(base + hash, { waitUntil: 'networkidle' });
  if (reload) await page.reload({ waitUntil: 'networkidle' });
};

for (const [vp, mobile] of [[{ width: 1440, height: 900 }, false], [{ width: 390, height: 844 }, true]]) {
  await shoot('1-accueil', vp, mobile, (p) => go(p, '#/'));
  await shoot('2-departement', vp, mobile, async (p) => {
    await go(p, `#/dept/${bigDept}`);
    // Keep the page short: only the first panels.
    await p.addStyleTag({ content: '.tender-list > li:nth-child(n+5){display:none}' });
    // Open the favorites of the first lot of the first panel.
    const btn = p.locator('.tender-list > li:first-child .lot-foot .text-button').first();
    if (await btn.count()) await btn.click();
  });
  await shoot('3-avis-beaucoup-de-lots', vp, mobile, (p) => go(p, `#/ao/${many.id}`));
  await shoot('4-verification', vp, mobile, async (p) => {
    await go(p, '#/verification');
    await p.waitForTimeout(1600);
    // Open a found case: click the 60th yellow square.
    await p.locator('.sq-found').nth(60).click();
    await p.mouse.move(0, 0);
    await p.waitForTimeout(800);
  });
  await shoot('5-methode', vp, mobile, (p) => go(p, '#/methode'));
  await shoot('6-entreprises', vp, mobile, async (p) => {
    await go(p, '#/entreprises');
    await p.locator('.firm-search input').fill(searchWord);
    await p.waitForTimeout(300);
  });
  await shoot('7-entreprise-grosse', vp, mobile, (p) => go(p, `#/entreprise/${bigFirm}`));
  if (hiddenFirm) await shoot('8-entreprise-non-diffusible', vp, mobile, (p) => go(p, `#/entreprise/${hiddenFirm}`));
  if (noOpenFirm) await shoot('9-entreprise-sans-lot', vp, mobile, (p) => go(p, `#/entreprise/${noOpenFirm}`));
  await shoot('10-siren-inconnu', vp, mobile, (p) => go(p, '#/entreprise/123456789'));
}
await browser.close();
console.log(`shots in ${outDir}; big dept ${bigDept}; many-lots tender ${many.id} (${many.lots} lots); ` +
  `firms: big ${bigFirm}, hidden ${hiddenFirm}, no open lot ${noOpenFirm}, search "${searchWord}"`);
console.log(foreign.size ? `FOREIGN REQUESTS:\n${[...foreign].join('\n')}` : 'no request outside the origin');
if (errors.length) console.log(`PAGE ERRORS:\n${errors.join('\n')}`);
