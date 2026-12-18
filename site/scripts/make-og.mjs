// Renders the share image public/og.png (1200 x 630) and the PNG icons, in the identity of atelier-platon.ai:
// paper, ink, the title in Bricolage Grotesque with "favori" underlined in yellow, and a piece of planche (the map).
// Fonts come from node_modules (@fontsource-variable), the map from src/map/france.json; nothing is fetched.
import { chromium } from 'playwright';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { homedir } from 'node:os';

const here = dirname(fileURLToPath(import.meta.url));
const read = (p) => readFileSync(resolve(here, p));
// Inlined as data URIs: a page set with setContent cannot read local files.
const font = (p) => `data:font/woff2;base64,${read(`../node_modules/@fontsource-variable/${p}`).toString('base64')}`;
const candidates = [chromium.executablePath(), `${homedir()}/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome`, '/usr/bin/google-chrome'];
const browser = await chromium.launch({ executablePath: candidates.find((p) => existsSync(p)) });

// The map, colored like the site when local data exist (blue to white, the more tenders the lighter).
const map = JSON.parse(read('../src/map/france.json'));
const metaPath = resolve(here, '../public/data/meta.json');
const meta = existsSync(metaPath) ? JSON.parse(readFileSync(metaPath, 'utf8')) : null;
const counts = Object.fromEntries((meta?.departments ?? []).map((d) => [d.code, d.tenders]));
const ramp = ['#2C5AA6', '#4A75BA', '#7FA1D8', '#C5D6F1', '#FFFFFF'];
const values = Object.values(counts).filter((x) => x > 0).sort((a, b) => a - b);
const bounds = [0.2, 0.4, 0.6, 0.8].map((p) => values[Math.floor(p * values.length)] ?? 0);
const fill = (code, i) => {
  if (!values.length) return ramp[i % ramp.length];
  const n = counts[code] ?? 0;
  if (!n) return '#10428E';
  let k = 0;
  while (k < bounds.length && n >= bounds[k]) k++;
  return ramp[k];
};
const paths = map.shapes
  .map((s, i) => `<path d="${s.d}" fill="${fill(s.code, i)}" stroke="${fill(s.code, i) === '#10428E' ? 'rgba(255,255,255,.55)' : '#10428E'}" stroke-width="1.1" stroke-linejoin="round"/>`)
  .join('');

const mark = (size) =>
  `<svg width="${size}" height="${size}" viewBox="0 0 24 24"><rect width="24" height="24" rx="2" fill="#10428E"/><rect x="3.5" y="3.5" width="17" height="17" fill="none" stroke="#fff" stroke-opacity=".7"/><path d="M7 8.5h10M7 12h7" stroke="#fff" stroke-width="1.2"/><path d="M7 16h6" stroke="#F4C20D" stroke-width="2.2"/></svg>`;

const css = `
@font-face{font-family:B;font-weight:200 800;font-stretch:75% 100%;src:url(${font('bricolage-grotesque/files/bricolage-grotesque-latin-standard-normal.woff2')}) format('woff2-variations')}
*{box-sizing:border-box;margin:0}
body{width:1200px;height:630px;overflow:hidden;background:#EEEDE9;color:#15171A;font-family:B;font-optical-sizing:auto;display:grid;grid-template-columns:1fr 470px;gap:56px;padding:56px 64px 56px 72px}
.l{display:flex;flex-direction:column;justify-content:space-between}
.brand{display:flex;align-items:center;gap:12px;font-weight:650;font-size:26px;letter-spacing:-.015em}
h1{font-weight:700;font-size:70px;line-height:1;letter-spacing:-.026em;text-wrap:balance}
h1 u{text-decoration-color:#F4C20D;text-decoration-thickness:.13em;text-underline-offset:.14em;text-decoration-skip-ink:none}
.sub{font-size:24px;line-height:1.4;color:#5B5E66;max-width:26ch}
.cote{font-size:13px;font-weight:600;font-stretch:75%;letter-spacing:.1em;text-transform:uppercase;color:#D9E3F6}
.planche{background:#10428E;padding:9px;color:#fff;align-self:stretch;display:flex}
.frame{border:1px solid rgba(255,255,255,.32);flex:1;display:flex;flex-direction:column}
.draw{flex:1;padding:22px 22px 10px;display:flex;flex-direction:column;gap:6px}
.draw svg{flex:1;width:100%;height:100%}
.cart{display:flex;gap:1px;background:rgba(255,255,255,.32);border-top:1px solid rgba(255,255,255,.32)}
.cart div{flex:1;background:#10428E;padding:9px 12px 10px}
.cart div.w{flex:1.9}
.cart div:not(.w){flex:none;padding-right:16px}
.cart b{display:block;white-space:nowrap;font-weight:500;font-size:17px;margin-top:2px;font-variant-numeric:tabular-nums}
`;
const html = `<!doctype html><html lang="fr"><head><meta charset="utf-8"><style>${css}</style></head><body>
<div class="l">
  <div class="brand">${mark(30)}Favoris travaux</div>
  <h1>Qui est <u>favori</u> pour chaque appel d'offres de travaux\u00a0?</h1>
  <p class="sub">Les 5 entreprises les mieux placées, et la vérification sur 2026.</p>
</div>
<div class="planche"><div class="frame">
  <div class="draw"><span class="cote">Appels d'offres ouverts par département</span>
    <svg viewBox="40 0 950 900" preserveAspectRatio="xMidYMid meet">${paths}</svg></div>
  <div class="cart">
    <div class="w"><span class="cote">Dessin</span><b>Appels d'offres ouverts</b></div>
    <div><span class="cote">Source</span><b>BOAMP</b></div><div><span class="cote">Relevé</span><b>Chaque nuit</b></div>
  </div>
</div></div>
</body></html>`;

const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
await page.setContent(html, { waitUntil: 'load' });
await page.evaluate(() => document.fonts.ready);
await page.screenshot({ path: resolve(here, '../public/og.png') });

// Icons: the same mark as public/favicon.svg.
const icon = (size, rx) => `<!doctype html><html><body style="margin:0;background:transparent">
<svg width="${size}" height="${size}" viewBox="0 0 32 32"><rect width="32" height="32" rx="${rx}" fill="#10428E"/><rect x="4.5" y="4.5" width="23" height="23" fill="none" stroke="#fff" stroke-opacity=".75" stroke-width="1.2"/><path d="M9 11.5h14M9 16h9" stroke="#fff" stroke-width="1.6"/><path d="M9 21.5h8" stroke="#F4C20D" stroke-width="3"/></svg></body></html>`;
for (const [size, rx, name] of [[180, 0, 'apple-touch-icon.png'], [32, 3, 'favicon-32.png']]) {
  const p = await browser.newPage({ viewport: { width: size, height: size } });
  await p.setContent(icon(size, rx));
  await p.screenshot({ path: resolve(here, `../public/${name}`), omitBackground: true });
  await p.close();
}
await browser.close();
console.log('wrote public/og.png, public/apple-touch-icon.png, public/favicon-32.png');
