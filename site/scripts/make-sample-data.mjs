// Writes sample data in public/data/, in the exact format of CONTRACT.md, for development.
// Every company and buyer name is visibly fictitious. meta.json carries "sample": true.
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const out = resolve(here, '../public/data');
const map = JSON.parse(readFileSync(resolve(here, '../src/map/france.json'), 'utf8'));
const DEPTS = [...map.shapes, ...map.dom].map((s) => ({ code: s.code, name: s.name }));

// Deterministic PRNG (mulberry32).
let seed = 20261218;
function rnd() {
  seed |= 0;
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
const pick = (a) => a[Math.floor(rnd() * a.length)];
const int = (lo, hi) => lo + Math.floor(rnd() * (hi - lo + 1));
const chance = (p) => rnd() < p;
const pad = (n, w) => String(n).padStart(w, '0');

// Tender counts per department: a few big ones, a long tail, some at zero.
const BIG = { 44: 118, 59: 104, 33: 92, 75: 88, 69: 84, 93: 72, 13: 70 };
const ZERO = new Set(['976', '973', '48', '90', '23', '05', '15', '52']);
const counts = {};
for (const d of DEPTS) {
  if (BIG[d.code]) counts[d.code] = BIG[d.code];
  else if (ZERO.has(d.code)) counts[d.code] = 0;
  else if (chance(0.55)) counts[d.code] = int(6, 18);
  else counts[d.code] = int(1, 5);
}
const total = Object.values(counts).reduce((a, b) => a + b, 0);

const WORKS = [
  'Réhabilitation', 'Construction', 'Rénovation énergétique', 'Extension', 'Réfection', 'Aménagement',
  'Restructuration', 'Mise en accessibilité', 'Remplacement des menuiseries', 'Travaux de voirie',
  'Requalification', 'Démolition et reconstruction', 'Désamiantage et réhabilitation', 'Entretien',
];
const OBJECTS = [
  "du groupe scolaire", "de la salle polyvalente", "de la mairie", "du gymnase", "de la médiathèque",
  "du centre technique municipal", "de la crèche", "des vestiaires du stade", "de 42 logements collectifs",
  "de la rue principale", "du réseau d'assainissement", "de la station d'épuration", "du collège",
  "de l'église", "du cimetière", "de la piscine intercommunale", "des berges", "du parking relais",
  "d'un pôle de santé", "de la caserne de pompiers", "de l'EHPAD", "du lycée professionnel",
];
const TAILS = [
  ", y compris désamiantage préalable, mise en conformité incendie et accessibilité des personnes à mobilité réduite",
  " en site occupé, avec phasage des travaux pendant les vacances scolaires",
  " et création d'un préau, d'un local vélos et de places de stationnement",
  ", comprenant le remplacement de la chaufferie fioul par une chaufferie bois granulés et la reprise des réseaux de chauffage",
  " (tranche ferme et deux tranches optionnelles)",
];
const LOT_TITLES = [
  ['Gros œuvre', '45223220'], ['Désamiantage', '45262660'], ['Charpente bois', '45261100'],
  ['Couverture zinguerie', '45261000'], ['Étanchéité', '45261420'], ['Menuiseries extérieures aluminium', '45421100'],
  ['Menuiseries intérieures bois', '45421000'], ['Plâtrerie isolation faux plafonds', '45324000'],
  ['Électricité courants forts et faibles', '45311000'], ['Plomberie sanitaires', '45330000'],
  ['Chauffage ventilation climatisation', '45331000'], ['Peinture revêtements muraux', '45442100'],
  ['Revêtements de sols souples', '45432110'], ['Carrelage faïence', '45431000'], ['Serrurerie métallerie', '45262670'],
  ['VRD espaces verts', '45233000'], ['Terrassement', '45112000'], ['Ascenseur', '45313100'],
  ['Façades ravalement', '45443000'], ['Voirie enrobés', '45233252'], ['Signalisation horizontale', '45233221'],
  ['Réseaux humides', '45232400'], ['Éclairage public', '45316110'], ['Nettoyage de fin de chantier', '90911000'],
];
const LONG_LOT = "Lot technique regroupant chauffage, ventilation double flux, plomberie, sanitaires, désenfumage mécanique et gestion technique centralisée du bâtiment";
const PROCS = ['Procédure adaptée', 'Procédure adaptée', 'Procédure adaptée', "Appel d'offres ouvert", 'Procédure négociée'];
const TRADES = {
  'Gros': 'Gros œuvre', 'Désamiantage': 'Désamiantage', 'Charpente': 'Charpente', 'Couverture': 'Couverture', 'Étanchéité': 'Étanchéité',
  'Menuiseries': 'Menuiserie', 'Plâtrerie': 'Plâtrerie', 'Électricité': 'Électricité', 'Plomberie': 'Plomberie', 'Chauffage': 'Génie climatique',
  'Peinture': 'Peinture', 'Revêtements': 'Revêtements de sols', 'Carrelage': 'Carrelage', 'Serrurerie': 'Serrurerie', 'VRD': 'VRD',
  'Terrassement': 'Terrassement', 'Ascenseur': 'Ascenseurs', 'Façades': 'Façades', 'Voirie': 'Voirie', 'Signalisation': 'Signalisation',
  'Réseaux': 'Réseaux', 'Éclairage': 'Éclairage public', 'Nettoyage': 'Nettoyage', 'Lot': 'Génie climatique',
};
const TRADE_OF = (t) => TRADES[t.split(' ')[0]] ?? 'Bâtiment';

// Fictitious firms: a pool per department plus national ones.
let firmSeq = 0;
const firm = (long = false) => {
  firmSeq += 1;
  const n = pad(firmSeq, 3);
  const name = long
    ? `SOCIÉTÉ EXEMPLE DE TRAVAUX PUBLICS, BÂTIMENT ET GÉNIE CIVIL DU GRAND OUEST N° ${n}`
    : pick(['ENTREPRISE EXEMPLE', 'ENTREPRISE EXEMPLE', 'BTP EXEMPLE', 'SARL EXEMPLE', 'EXEMPLE CONSTRUCTION', 'EXEMPLE RÉSEAUX ET VOIRIE']) + ` ${n}`;
  return { siren: pad(100000000 + firmSeq * 7919, 9), name };
};
const national = Array.from({ length: 30 }, () => firm());
const poolOf = {};
const pool = (code) => (poolOf[code] ??= Array.from({ length: 24 }, () => firm(chance(0.04))));

const buyerOf = (code) => {
  const k = int(1, 40);
  return pick([
    `COMMUNE EXEMPLE ${code}-${pad(k, 2)}`, `COMMUNE EXEMPLE ${code}-${pad(k, 2)}`, `VILLE EXEMPLE ${code}-${pad(k, 2)}`,
    `DÉPARTEMENT EXEMPLE ${code}`, `OFFICE PUBLIC DE L'HABITAT EXEMPLE ${code}`,
    `COMMUNAUTÉ D'AGGLOMÉRATION EXEMPLE ${code}-${pad(k, 2)}`,
    `SYNDICAT INTERCOMMUNAL EXEMPLE D'ÉNERGIE, D'EAU POTABLE ET D'ASSAINISSEMENT DES COMMUNES DU ${code}-${pad(k, 2)}`,
  ]);
};

const now = Date.now();
const DAY = 86400000;
const iso = (t) => new Date(t).toISOString().slice(0, 10);

function lotCount() {
  if (chance(0.5)) return 1;
  if (chance(0.035)) return int(16, 24);
  const r = rnd();
  return 2 + Math.floor(-Math.log(1 - r) * 4.4) % 13;
}

function makeFavorites(code, buyerKnown) {
  if (chance(0.035)) return [];
  const n = chance(0.07) ? int(1, 4) : 5;
  const firms = new Set();
  const list = [];
  while (list.length < n) {
    const f = chance(0.15) ? pick(national) : pick(pool(code));
    if (firms.has(f.siren)) continue;
    firms.add(f.siren);
    list.push(f);
  }
  let p = 0.06 + rnd() * 0.39;
  return list.map((f, i) => {
    if (i > 0) p = Math.max(0.02, p * (0.45 + rnd() * 0.5));
    const buyerWins = buyerKnown && chance(i === 0 ? 0.7 : 0.35) ? int(1, 9) : chance(0.2) ? null : 0;
    const reasons = chance(0.04)
      ? null
      : {
          buyer_wins: buyerWins,
          buyer_last_year: buyerWins ? int(2019, 2026) : null,
          dept_trade_wins: chance(0.1) ? null : int(0, 60),
          similar_wins: chance(0.1) ? null : int(0, 12),
          total_wins: int(1, 400),
        };
    const evidence = chance(0.15)
      ? []
      : Array.from({ length: int(1, 2) }, () => ({
          title: `${pick(WORKS)} ${pick(OBJECTS)}${chance(0.2) ? pick(TAILS) : ''}`,
          year: int(2019, 2026),
          same_buyer: buyerWins ? chance(0.6) : false,
        }));
    return { siren: f.siren, name: f.name, p, reasons, evidence };
  }).map((f, _, all) => {
    // Calibrated probabilities of the 5 favorites never sum above 1: cap the sum at 0.92.
    const sum = all.reduce((s, x) => s + x.p, 0);
    const k = sum > 0.92 ? 0.92 / sum : 1;
    return { ...f, p: Math.max(0.02, Math.round(f.p * k * 1000) / 1000) };
  });
}

rmSync(out, { recursive: true, force: true });
mkdirSync(resolve(out, 'dept'), { recursive: true });

let seq = 120000;
const index = [];
const deptMeta = [];
let lotsTotal = 0;
for (const d of DEPTS) {
  const n = counts[d.code];
  if (!n) continue;
  const tenders = [];
  for (let i = 0; i < n; i++) {
    seq += int(1, 9);
    const id = `26-${seq}`;
    const nLots = lotCount();
    const buyerKnown = chance(0.88);
    let title = `${pick(WORKS)} ${pick(OBJECTS)}`;
    if (chance(0.35)) title += pick(TAILS);
    if (chance(0.03)) title = (title + pick(TAILS) + pick(TAILS) + pick(TAILS)).slice(0, 300);
    const deadline = new Date(now + (0.3 + rnd() * rnd() * 55) * DAY);
    deadline.setUTCHours(pick([10, 11, 12, 16]), 0, 0, 0);
    const lotDefs = [...LOT_TITLES].sort(() => rnd() - 0.5);
    const lots = [];
    if (nLots === 1) {
      const def = pick(LOT_TITLES);
      lots.push({ n: chance(0.6) ? 0 : 1, title: '', cpv: def[1], confidence: 0, favorites: makeFavorites(d.code, buyerKnown) });
      if (lots[0].n === 1) lots[0].title = def[0];
    } else {
      for (let k = 0; k < nLots; k++) {
        const def = lotDefs[k % lotDefs.length];
        const t = k >= lotDefs.length ? `${def[0]} (tranche ${Math.floor(k / lotDefs.length) + 1})` : def[0];
        lots.push({ n: k + 1, title: chance(0.02) ? LONG_LOT : t, cpv: def[1], confidence: 0, favorites: makeFavorites(d.code, buyerKnown) });
      }
    }
    for (const l of lots) l.confidence = Math.round(l.favorites.reduce((s, f) => s + f.p, 0) * 1000) / 1000;
    lotsTotal += lots.length;
    tenders.push({
      id,
      title,
      buyer: buyerOf(d.code),
      buyer_siren: pad(200000000 + int(0, 99999999), 9),
      published: iso(now - int(1, 30) * DAY),
      deadline: deadline.toISOString().replace('.000Z', '+00:00'),
      url: `https://www.boamp.fr/pages/avis/?q=idweb:${id}`,
      procedure: pick(PROCS),
      trades: [...new Set(lots.map((l) => TRADE_OF(l.title || pick(LOT_TITLES)[0])))].slice(0, 3),
      buyer_known: buyerKnown,
      lots,
    });
  }
  tenders.sort((a, b) => a.deadline.localeCompare(b.deadline));
  writeFileSync(resolve(out, `dept/${d.code}.json`), JSON.stringify({ code: d.code, name: d.name, tenders }));
  deptMeta.push({ code: d.code, name: d.name, tenders: n, lots: tenders.reduce((s, t) => s + t.lots.length, 0) });
  for (const t of tenders) index.push({ id: t.id, dept: d.code, title: t.title, buyer: t.buyer, deadline: t.deadline, lots: t.lots.length });
}
index.sort((a, b) => a.deadline.localeCompare(b.deadline));
writeFileSync(resolve(out, 'tenders.json'), JSON.stringify(index));

// Verification cases: 2,129 tenders of 2026, about 37 % found, 42 % missed in the list, 21 % absent.
const N = 2129;
const cases = [];
const start = Date.UTC(2026, 0, 6);
const end = Date.UTC(2026, 11, 10);
const weighted = DEPTS.filter((d) => counts[d.code] > 0);
for (let i = 0; i < N; i++) {
  const bigCode = pick(Object.keys(BIG));
  const d = chance(0.4) ? DEPTS.find((x) => x.code === bigCode) : pick(weighted);
  const r = rnd();
  const rank = r < 0.367 ? (chance(0.42) ? 1 : int(2, 5)) : r < 0.79 ? (chance(0.4) ? int(6, 10) : int(11, 260)) : null;
  const favs = [];
  while (favs.length < 5) {
    const f = chance(0.15) ? pick(national) : pick(pool(d.code));
    if (!favs.some((x) => x.siren === f.siren)) favs.push(f);
  }
  let winner;
  if (rank && rank <= 5) winner = favs[rank - 1];
  else {
    do winner = chance(0.5) ? firm(chance(0.03)) : pick(pool(d.code));
    while (favs.some((x) => x.siren === winner.siren));
  }
  const awarded = start + rnd() * (end - start);
  const multi = chance(0.45);
  cases.push({
    id: `26-${pad(int(1000, 99999), 5)}`,
    title: `${pick(WORKS)} ${pick(OBJECTS)}${chance(0.3) ? pick(TAILS) : ''}`,
    lot: multi ? `Lot ${int(1, 12)} : ${pick(LOT_TITLES)[0]}` : '',
    buyer: buyerOf(d.code),
    dept: d.code,
    published: iso(awarded - int(40, 120) * DAY),
    awarded: iso(awarded),
    favorites: favs.map((f) => ({ siren: f.siren, name: f.name })),
    winner: { siren: winner.siren, name: winner.name },
    rank,
  });
}
cases.sort((a, b) => b.awarded.localeCompare(a.awarded));
const share = (f) => Math.round((cases.filter(f).length / N) * 1000) / 1000;
const summary = {
  n: N,
  top1: share((c) => c.rank === 1),
  top5: share((c) => c.rank && c.rank <= 5),
  top10: share((c) => c.rank && c.rank <= 10),
  incumbent_top5: 0.197,
  period: '2026',
};
writeFileSync(resolve(out, 'scoreboard.json'), JSON.stringify({ summary, cases }));

deptMeta.sort((a, b) => b.tenders - a.tenders || a.code.localeCompare(b.code));
const meta = {
  generated_at: new Date(now).toISOString().replace(/\.\d+Z$/, 'Z'),
  history_until: iso(now - 12 * DAY),
  open_tenders: total,
  open_lots: lotsTotal,
  departments: deptMeta,
  model: { test_queries: N, test_period: '2026', top1: summary.top1, top5: summary.top5, top10: summary.top10, incumbent_top5: 0.197, recall: 0.791, firms: 51483, contracts: 617372 },
  sample: true,
};
writeFileSync(resolve(out, 'meta.json'), JSON.stringify(meta));

const single = index.filter((t) => t.lots === 1).length;
console.log(`sample data in ${out}: ${total} tenders, ${lotsTotal} lots, ${deptMeta.length} departments with tenders, ` +
  `${Math.round((100 * single) / total)} % single-lot, ${index.filter((t) => t.lots > 15).length} with more than 15 lots; ` +
  `scoreboard top5 ${summary.top5}, absent ${share((c) => c.rank === null)}`);
