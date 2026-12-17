// Builds the embedded department map (src/map/france.json) from france-geojson.
// Usage: node scripts/build-map.mjs <departements-version-simplifiee.geojson> <departements-avec-outre-mer.geojson>
// Source: https://github.com/gregoiredavid/france-geojson (IGN Admin Express, Licence Ouverte / Etalab).
// Run once; the output is committed so the site never fetches map data at runtime.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { geoConicConformal, geoMercator } from 'd3-geo';
import { topology } from 'topojson-server';
import { merge, feature } from 'topojson-client';

const here = dirname(fileURLToPath(import.meta.url));
const [simplePath, omPath] = process.argv.slice(2);
if (!simplePath || !omPath) {
  console.error('usage: node scripts/build-map.mjs <simplified metro geojson> <geojson with overseas>');
  process.exit(1);
}
const metro = JSON.parse(readFileSync(simplePath, 'utf8'));
const om = JSON.parse(readFileSync(omPath, 'utf8'));

// Layout of the SVG, in viewBox units.
const W = 1000;
const METRO_BOX = [[16, 16], [984, 900]];
const IDF_BOX = { x: 8, y: 8, w: 210, h: 190 };
const DOM_Y = 930;
const DOM_H = 120;
const DOM_CODES = ['971', '972', '973', '974', '976'];
const IDF_CODES = ['75', '92', '93', '94'];

// Merge 2A and 2B into a single Corsica feature with code "20".
const topo = topology({ d: metro }, 1e6);
const geoms = topo.objects.d.geometries;
const corsica = merge(topo, geoms.filter((g) => ['2A', '2B'].includes(g.properties.code)));
const metroFeatures = feature(topo, topo.objects.d).features.filter((f) => !['2A', '2B'].includes(f.properties.code));
metroFeatures.push({ type: 'Feature', properties: { code: '20', nom: 'Corse' }, geometry: corsica });

const round = (v) => Math.round(v * 10) / 10;

// Douglas-Peucker on a projected ring.
function simplify(points, tol) {
  if (points.length < 4 || tol <= 0) return points;
  const keep = new Uint8Array(points.length);
  keep[0] = keep[points.length - 1] = 1;
  // A closed ring starts and ends on the same point: split it at the farthest point first.
  let far = 1, farD = -1;
  for (let i = 1; i < points.length - 1; i++) {
    const d = Math.hypot(points[i][0] - points[0][0], points[i][1] - points[0][1]);
    if (d > farD) { farD = d; far = i; }
  }
  keep[far] = 1;
  const stack = [[0, far], [far, points.length - 1]];
  while (stack.length) {
    const [a, b] = stack.pop();
    const [ax, ay] = points[a];
    const [bx, by] = points[b];
    const dx = bx - ax, dy = by - ay;
    const len = Math.hypot(dx, dy) || 1e-9;
    let best = -1, bestD = 0;
    for (let i = a + 1; i < b; i++) {
      const d = Math.abs(dy * points[i][0] - dx * points[i][1] + bx * ay - by * ax) / len;
      if (d > bestD) { bestD = d; best = i; }
    }
    if (bestD > tol && best > 0) { keep[best] = 1; stack.push([a, best], [best, b]); }
  }
  return points.filter((_, i) => keep[i]);
}

function polygonsOf(geometry) {
  if (geometry.type === 'Polygon') return [geometry.coordinates];
  if (geometry.type === 'MultiPolygon') return geometry.coordinates;
  return [];
}

function ringArea(r) {
  let s = 0;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++) s += (r[j][0] + r[i][0]) * (r[j][1] - r[i][1]);
  return s / 2;
}

function pointInRing(x, y, r) {
  let inside = false;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
    const [xi, yi] = r[i], [xj, yj] = r[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

function distToSegment(x, y, [ax, ay], [bx, by]) {
  const dx = bx - ax, dy = by - ay;
  const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
  return Math.hypot(x - ax - t * dx, y - ay - t * dy);
}

// Approximate pole of inaccessibility of the largest polygon: where the label goes.
function labelPoint(polys) {
  let biggest = null, bestArea = -1;
  for (const p of polys) {
    const a = Math.abs(ringArea(p[0]));
    if (a > bestArea) { bestArea = a; biggest = p; }
  }
  const outer = biggest[0];
  const xs = outer.map((p) => p[0]), ys = outer.map((p) => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  let best = [(x0 + x1) / 2, (y0 + y1) / 2], bestD = -1;
  const N = 40;
  for (let i = 0; i <= N; i++) {
    for (let j = 0; j <= N; j++) {
      const x = x0 + ((x1 - x0) * i) / N, y = y0 + ((y1 - y0) * j) / N;
      if (!pointInRing(x, y, outer)) continue;
      if (biggest.slice(1).some((h) => pointInRing(x, y, h))) continue;
      let d = Infinity;
      for (const ring of biggest) for (let k = 0; k < ring.length - 1; k++) d = Math.min(d, distToSegment(x, y, ring[k], ring[k + 1]));
      // Label boxes are wider than tall: penalise points close to the left or right edges a little.
      if (d > bestD) { bestD = d; best = [x, y]; }
    }
  }
  return { x: round(best[0]), y: round(best[1]), room: round(bestD) };
}

function toShape(f, projection, tol) {
  const polys = polygonsOf(f.geometry)
    .map((poly) => poly.map((ring) => simplify(ring.map((c) => projection(c)), tol)))
    .filter((poly) => poly[0].length >= 4 && Math.abs(ringArea(poly[0])) > 0.6);
  if (!polys.length) throw new Error(`empty shape for ${f.properties.code}`);
  const d = polys
    .map((poly) => poly.map((ring) => 'M' + ring.slice(0, -1).map(([x, y]) => `${round(x)},${round(y)}`).join('L') + 'Z').join(''))
    .join('');
  return { code: f.properties.code, name: f.properties.nom, d, label: labelPoint(polys) };
}

// Mainland and Corsica.
const metroCollection = { type: 'FeatureCollection', features: metroFeatures };
const metroProj = geoConicConformal().parallels([44, 49]).rotate([-3, 0]).fitExtent(METRO_BOX, metroCollection);
const shapes = metroFeatures.map((f) => toShape(f, metroProj, 0.35));
const height0 = Math.max(...shapes.flatMap((s) => s.d.match(/,-?[\d.]+/g).map((v) => +v.slice(1))));

// Paris and the inner ring, enlarged.
const idfFeatures = metroFeatures.filter((f) => IDF_CODES.includes(f.properties.code));
const pad = 14;
const idfProj = geoConicConformal().parallels([44, 49]).rotate([-3, 0])
  .fitExtent([[IDF_BOX.x + pad, IDF_BOX.y + pad + 14], [IDF_BOX.x + IDF_BOX.w - pad, IDF_BOX.y + IDF_BOX.h - pad]], { type: 'FeatureCollection', features: idfFeatures });
const idf = idfFeatures.map((f) => toShape(f, idfProj, 0.2));
// Frame of the zoomed area on the main map.
const [[fx0, fy0], [fx1, fy1]] = [metroProj([2.15, 48.95]), metroProj([2.6, 48.7])];
const idfFrame = { x: round(Math.min(fx0, fx1)), y: round(Math.min(fy0, fy1)), w: round(Math.abs(fx1 - fx0)), h: round(Math.abs(fy1 - fy0)) };

// Overseas departments, each in its own box on a row under the mainland.
const domW = (W - 32 - 4 * 12) / 5;
const dom = DOM_CODES.map((code, i) => {
  const f = om.features.find((x) => x.properties.code === code);
  const box = { x: round(16 + i * (domW + 12)), y: DOM_Y, w: round(domW), h: DOM_H };
  const proj = geoMercator().fitExtent([[box.x + 12, box.y + 26], [box.x + box.w - 12, box.y + box.h - 10]], f);
  return { ...toShape(f, proj, 0.3), box };
});

const out = {
  source: 'france-geojson (gregoiredavid), IGN Admin Express, Licence Ouverte / Open Licence Etalab',
  viewBox: [0, 0, W, DOM_Y + DOM_H + 8],
  metroHeight: round(height0),
  shapes,
  idf: { box: IDF_BOX, frame: idfFrame, shapes: idf },
  dom,
};
const target = resolve(here, '../src/map/france.json');
mkdirSync(dirname(target), { recursive: true });
writeFileSync(target, JSON.stringify(out));
console.log(`wrote ${target}: ${shapes.length} mainland shapes, ${idf.length} inset, ${dom.length} overseas, ${(JSON.stringify(out).length / 1024).toFixed(0)} KiB, mainland bottom y=${round(height0)}`);
