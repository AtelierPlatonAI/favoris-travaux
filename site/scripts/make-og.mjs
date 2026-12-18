// Renders the share image public/og.png (1200 x 630) and the PNG icons, in the site-board style.
// Fonts come from node_modules (@fontsource), nothing is fetched.
import { chromium } from 'playwright';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { homedir } from 'node:os';

const here = dirname(fileURLToPath(import.meta.url));
// Inlined as data URIs: a page set with setContent cannot read local files.
const font = (pkg, file) => `data:font/woff2;base64,${readFileSync(resolve(here, `../node_modules/@fontsource/${pkg}/files/${file}`)).toString('base64')}`;
const candidates = [chromium.executablePath(), `${homedir()}/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome`, '/usr/bin/google-chrome'];
const browser = await chromium.launch({ executablePath: candidates.find((p) => existsSync(p)) });

const css = `
@font-face{font-family:BS;font-weight:800;src:url(${font('big-shoulders-display', 'big-shoulders-display-latin-800-normal.woff2')})}
@font-face{font-family:BS;font-weight:900;src:url(${font('big-shoulders-display', 'big-shoulders-display-latin-900-normal.woff2')})}
@font-face{font-family:PS;font-weight:600;src:url(${font('ibm-plex-sans', 'ibm-plex-sans-latin-600-normal.woff2')})}
@font-face{font-family:PS;font-weight:400;src:url(${font('ibm-plex-sans', 'ibm-plex-sans-latin-400-normal.woff2')})}
@font-face{font-family:PM;font-weight:500;src:url(${font('ibm-plex-mono', 'ibm-plex-mono-latin-500-normal.woff2')})}
*{box-sizing:border-box;margin:0}
body{width:1200px;height:630px;background:#FAF8F2;border-top:28px solid #FFC800;font-family:PS;color:#131D3B;padding:40px 64px 56px;display:flex;gap:48px}
.l{flex:1;display:flex;flex-direction:column;justify-content:center;gap:24px}
h1{font-family:BS;font-weight:900;font-size:76px;line-height:.9;text-transform:uppercase;color:#1D43A6}
.sub{font-size:24px;line-height:1.35;max-width:24ch}
.brand{font-family:BS;font-weight:800;font-size:30px;text-transform:uppercase;display:flex;align-items:center;gap:12px}
.panel{width:560px;flex:none;align-self:center;background:#fff;border:3px solid #1D43A6;border-radius:3px;box-shadow:5px 5px 0 #C3D2EC}
.head{background:#1D43A6;color:#fff;padding:16px 22px;display:flex;justify-content:space-between}
.tag{font-weight:600;font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:#C3D2EC}
.buyer{font-family:BS;font-weight:800;font-size:26px;text-transform:uppercase;margin-top:2px}
.date{font-family:PM;font-weight:500;font-size:20px;margin-top:4px}
.row{display:flex;gap:16px;padding:14px 22px;border-top:1px solid #C3D2EC;align-items:center}
.row:first-of-type{border-top:0}
.n{font-family:BS;font-weight:800;font-size:22px;width:64px;white-space:nowrap}
.t{font-size:15px;color:#56627E;width:112px;line-height:1.2}
.f{flex:1;position:relative;font-family:BS;font-weight:800;font-size:26px;line-height:32px;text-transform:uppercase;white-space:nowrap}
.f i{position:absolute;left:-4px;top:4px;height:26px;background:#FFC800;z-index:0;clip-path:polygon(0 6%,calc(100% - 3px) 0,100% 100%,3px 94%)}
.f span{position:relative}
.p{font-family:PM;font-weight:500;font-size:20px}
`;
const row = (n, lot, name, w, p) => `<div class="row"><div class="n">LOT ${n}</div><div class="t">${lot}</div><div class="f"><i style="width:${w}%"></i><span>${name}</span></div><div class="p">${p}\u202f%</div></div>`;
const html = `<!doctype html><html lang="fr"><head><meta charset="utf-8"><style>${css}</style></head><body>
<div class="l">
  <div class="brand"><svg width="34" height="34" viewBox="0 0 32 32"><rect x="1" y="1" width="30" height="30" rx="3" fill="#fff" stroke="#1D43A6" stroke-width="2"/><path d="M1 4a3 3 0 0 1 3-3h24a3 3 0 0 1 3 3v7H1z" fill="#1D43A6"/><rect x="6" y="15" width="20" height="6" fill="#FFC800"/><rect x="6" y="24" width="11" height="3" fill="#C3D2EC"/></svg>Favoris travaux</div>
  <h1>Qui est favori pour chaque appel d'offres de travaux\u00a0?</h1>
  <p class="sub">Les 5 entreprises les mieux placées, et la vérification sur 2026.</p>
</div>
<div class="panel">
  <div class="head"><div><div class="tag">Maître d'ouvrage</div><div class="buyer">Votre commune</div></div><div style="text-align:right"><div class="tag">Date limite</div><div class="date">29 janv.</div></div></div>
  ${row('01', 'Gros œuvre', 'Entreprise A', 34, 17)}${row('02', 'Charpente', 'Entreprise B', 18, 9)}${row('03', 'Couverture', 'Entreprise C', 44, 22)}${row('04', 'Électricité', 'Entreprise D', 24, 12)}
</div>
</body></html>`;

const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
await page.setContent(html, { waitUntil: 'load' });
await page.evaluate(() => document.fonts.ready);
await page.screenshot({ path: resolve(here, '../public/og.png') });

const icon = `<!doctype html><html><body style="margin:0;background:transparent">
<svg width="180" height="180" viewBox="0 0 32 32"><rect x="1" y="1" width="30" height="30" rx="3" fill="#fff" stroke="#1D43A6" stroke-width="2"/><path d="M1 4a3 3 0 0 1 3-3h24a3 3 0 0 1 3 3v7H1z" fill="#1D43A6"/><rect x="6" y="15" width="20" height="6" fill="#FFC800"/><rect x="6" y="24" width="11" height="3" fill="#C3D2EC"/></svg></body></html>`;
for (const [size, name] of [[180, 'apple-touch-icon.png'], [32, 'favicon-32.png']]) {
  const p = await browser.newPage({ viewport: { width: size, height: size } });
  await p.setContent(icon.replaceAll('width="180" height="180"', `width="${size}" height="${size}"`));
  await p.screenshot({ path: resolve(here, `../public/${name}`), omitBackground: true });
  await p.close();
}
await browser.close();
console.log('wrote public/og.png, public/apple-touch-icon.png, public/favicon-32.png');
