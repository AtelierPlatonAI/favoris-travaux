// Writes sample data in public/data/, in the exact format of CONTRACT.md, for development.
// Names look real but are invented (surnames, trades, places); meta.json carries "sample": true and the site shows a banner.
// Firm files (firms.json, firm/<siren>.json) are consistent with the tender files: same lots, same probabilities.
// Option --pad-firms: pad firms.json to 51,483 rows (rows without a firm file), to time the search at full size.
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const out = resolve(here, '../public/data');
const map = JSON.parse(readFileSync(resolve(here, '../src/map/france.json'), 'utf8'));
const DEPTS = [...map.shapes, ...map.dom].map((s) => ({ code: s.code, name: s.name }));
const PAD_FIRMS = process.argv.includes('--pad-firms');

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
function pickWeighted(a, w) {
  const ws = a.map(w);
  let r = rnd() * ws.reduce((x, y) => x + y, 0);
  for (let i = 0; i < a.length; i++) if ((r -= ws[i]) <= 0) return a[i];
  return a[a.length - 1];
}
const int = (lo, hi) => lo + Math.floor(rnd() * (hi - lo + 1));
const chance = (p) => rnd() < p;
const pad = (n, w) => String(n).padStart(w, '0');
const round2 = (x) => Math.round(x * 100) / 100;
const shuffle = (a) => a.map((x) => [rnd(), x]).sort((p, q) => p[0] - q[0]).map((p) => p[1]);

// Metropolitan departments sorted by distance, from the label points of the map: a firm works around its base.
const metro = map.shapes.map((s) => ({ code: s.code, x: s.label.x, y: s.label.y }));
const NEAR = Object.fromEntries(
  metro.map((a) => [
    a.code,
    metro
      .filter((b) => b.code !== a.code)
      .map((b) => ({ code: b.code, d: Math.hypot(a.x - b.x, a.y - b.y) }))
      .sort((p, q) => p.d - q.d)
      .map((b) => b.code),
  ]),
);
const nearOf = (code) => NEAR[code] ?? [];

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
  'du groupe scolaire', 'de la salle polyvalente', 'de la mairie', 'du gymnase', 'de la médiathèque',
  'du centre technique municipal', 'de la crèche', 'des vestiaires du stade', 'de 42 logements collectifs',
  'de la rue principale', "du réseau d'assainissement", "de la station d'épuration", 'du collège',
  "de l'église", 'du cimetière', 'de la piscine intercommunale', 'des berges', 'du parking relais',
  "d'un pôle de santé", 'de la caserne de pompiers', "de l'EHPAD", 'du lycée professionnel',
];
const TAILS = [
  ', y compris désamiantage préalable, mise en conformité incendie et accessibilité des personnes à mobilité réduite',
  ' en site occupé, avec phasage des travaux pendant les vacances scolaires',
  " et création d'un préau, d'un local vélos et de places de stationnement",
  ', comprenant le remplacement de la chaufferie fioul par une chaufferie bois granulés et la reprise des réseaux de chauffage',
  ' (tranche ferme et deux tranches optionnelles)',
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
const LONG_LOT = 'Lot technique regroupant chauffage, ventilation double flux, plomberie, sanitaires, désenfumage mécanique et gestion technique centralisée du bâtiment';
const PROCS = ['Procédure adaptée', 'Procédure adaptée', 'Procédure adaptée', "Appel d'offres ouvert", 'Procédure négociée'];
const TRADES = {
  'Gros': 'Gros œuvre', 'Désamiantage': 'Désamiantage', 'Charpente': 'Charpente', 'Couverture': 'Couverture', 'Étanchéité': 'Étanchéité',
  'Menuiseries': 'Menuiserie', 'Plâtrerie': 'Plâtrerie', 'Électricité': 'Électricité', 'Plomberie': 'Plomberie', 'Chauffage': 'Génie climatique',
  'Peinture': 'Peinture', 'Revêtements': 'Revêtements de sols', 'Carrelage': 'Carrelage', 'Serrurerie': 'Serrurerie', 'VRD': 'VRD',
  'Terrassement': 'Terrassement', 'Ascenseur': 'Ascenseurs', 'Façades': 'Façades', 'Voirie': 'Voirie', 'Signalisation': 'Signalisation',
  'Réseaux': 'Réseaux', 'Éclairage': 'Éclairage public', 'Nettoyage': 'Nettoyage', 'Lot': 'Génie climatique',
};
const TRADE_OF = (t) => TRADES[t.split(' ')[0]] ?? 'Bâtiment';

// 4-digit CPV labels, as pipeline/cpv.py.
const CPV4 = {
  '4511': 'Démolition et terrassement', '4521': 'Construction de bâtiments', '4522': "Ouvrages d'art et génie civil",
  '4523': 'Voirie, réseaux et canalisations', '4526': 'Charpente, couverture et travaux spéciaux', '4531': 'Électricité',
  '4532': 'Isolation', '4533': 'Plomberie, chauffage et ventilation', '4541': 'Plâtrerie', '4542': 'Menuiserie',
  '4543': 'Revêtements de sols et de murs', '4544': 'Peinture et vitrerie', '4545': 'Autres travaux de finition',
};
const TRADE_CPV4 = ['4521', '4523', '4523', '4526', '4531', '4533', '4542', '4544', '4543', '4532', '4511', '4522', '4541'];
// Words of a firm name, by trade.
const WORDS = {
  '4511': ['TERRASSEMENT', 'TERRASSEMENTS', 'DÉMOLITION'], '4521': ['BÂTIMENT', 'CONSTRUCTION', 'MAÇONNERIE', 'RÉNOVATION'],
  '4522': ['GÉNIE CIVIL', 'OUVRAGES'], '4523': ['TP', 'TRAVAUX PUBLICS', 'VRD', 'RÉSEAUX', 'ENROBÉS'],
  '4526': ['COUVERTURE', 'CHARPENTE', 'ÉTANCHÉITÉ', 'MÉTALLERIE'], '4531': ['ÉLECTRICITÉ', 'ÉLEC', 'ÉNERGIES'],
  '4532': ['ISOLATION'], '4533': ['PLOMBERIE CHAUFFAGE', 'GÉNIE CLIMATIQUE', 'THERMIQUE'], '4541': ['PLÂTRERIE', 'PLAQUISTE'],
  '4542': ['MENUISERIE', 'MENUISERIES', 'AGENCEMENT'], '4543': ['CARRELAGE', 'SOLS'], '4544': ['PEINTURE', 'DÉCORATION'],
};
const SURNAMES = [
  'LEROUX', 'MOREAU', 'GUÉRIN', 'LEFEBVRE', 'GIRARD', 'BONNET', 'FONTAINE', 'ROUSSEL', 'MERCIER', 'BLANCHARD', 'CHEVALIER',
  'GAUTHIER', 'PERRIN', 'MASSON', 'DUVAL', 'LEMAIRE', 'RENAUD', 'BARBIER', 'BRUN', 'COLIN', 'VIDAL', 'CARON', 'PICARD',
  'HUBERT', 'JOLY', 'GILLET', 'LAMBERT', 'BRETON', 'MARCHAND', 'PRÉVOST', 'TESSIER', 'CHAUVIN', 'BOUCHER', 'LECLERC',
  'POULAIN', 'HAMON', 'LE GALL', 'COSTE', 'FABRE', 'OLIVIER', 'BAILLY', 'RIVIÈRE', 'MAILLARD', 'CARPENTIER', 'LEBRETON',
  'GODARD', 'DELMAS', 'ARNAUD', 'BESSON', 'CHARPENTIER', 'LACROIX', 'MARTINEZ', 'FERREIRA', 'DA SILVA', 'RODRIGUES',
];
const FIRSTNAMES = ['JEAN-PIERRE', 'PATRICK', 'THIERRY', 'STÉPHANE', 'LAURENT', 'NICOLAS', 'CHRISTOPHE', 'DAVID', 'FRÉDÉRIC', 'SÉBASTIEN', 'PASCAL', 'JÉRÔME'];
const PLACES = [
  'ARMOR', 'OCÉANE', 'DU BOCAGE', 'DES ALPES', 'DU LITTORAL', 'DE LA VALLÉE', 'DU VAL DE LOIRE', 'DES FLANDRES', 'DU SUD-OUEST',
  'ATLANTIQUE', 'MÉDITERRANÉE', 'DU VEXIN', 'DU LYONNAIS', "DE L'ARTOIS", 'DU BÉARN', 'DES VOSGES', 'DU PAYS DE RETZ', 'DU MORVAN',
];
const COMMUNES = [
  'VILLENEUVE', 'MONTIGNY', 'SAINT-GERMAIN', 'BEAUMONT', 'CHÂTEAUNEUF', 'NEUVILLE', 'SAINTE-MARIE', 'LA CHAPELLE-SAINT-LUC',
  'SAINT-MARTIN', 'BOURG-LA-REINE', 'MONTREUIL', 'FONTENAY', 'SAINT-JULIEN', 'VILLEFRANCHE', 'BELLEVILLE', 'MARTIGNY',
  'SAINT-PIERRE', 'LE PLESSIS', 'MONTFORT', 'BOISSY', 'SAINT-CYR', 'LA ROCHE', 'VAUCRESSON', 'CHAMPAGNE', 'LONGUEVILLE',
  'SAINT-AUBIN', 'BRIE', 'LUZY', 'MAREUIL', 'SAINT-LAURENT', 'VERNEUIL', 'COURCELLES', 'SAINT-DENIS', 'BRÉVAL', 'ÉPINAY',
  'SAINT-HILAIRE', 'MONTAIGU', 'POUILLY', 'ROCHEFORT', 'SAINT-RÉMY', 'BEAULIEU', 'LA FERTÉ', 'SAINT-JEAN', 'SAINT-PAUL',
];

const now = Date.now();
const DAY = 86400000;
const iso = (t) => new Date(t).toISOString().slice(0, 10);
const RUN_YEAR = new Date(now).getUTCFullYear();
const HISTORY_UNTIL = now - 12 * DAY;

// ---------------------------------------------------------------------------------------------------------------
// Buyers: a pool per department, so that firms of a department share buyers.

let buyerSeq = 0;
const buyerPools = {};
function buyerPool(code) {
  if (buyerPools[code]) return buyerPools[code];
  const used = new Set();
  const list = [];
  const add = (name) => {
    if (used.has(name)) return;
    used.add(name);
    buyerSeq += 1;
    list.push({ siren: pad(210000000 + buyerSeq * 104729, 9), name });
  };
  while (list.length < 9) add(`COMMUNE DE ${pick(COMMUNES)}`);
  add(`COMMUNAUTÉ DE COMMUNES ${pick(PLACES)}`);
  add(`OFFICE PUBLIC DE L'HABITAT DE ${pick(COMMUNES)}`);
  add(`CENTRE HOSPITALIER DE ${pick(COMMUNES)}`);
  add(`COMMUNAUTÉ D'AGGLOMÉRATION DE ${pick(COMMUNES)}`);
  return (buyerPools[code] = list);
}

// ---------------------------------------------------------------------------------------------------------------
// Firms: a pool per department plus national ones. Each firm has a base, a trade and a size.

let firmSeq = 0;
const allFirms = [];
const usedNames = new Set();
function firmName({ cpv4, nat, ei, long }) {
  if (long) return `SOCIÉTÉ DE TRAVAUX PUBLICS, BÂTIMENT ET GÉNIE CIVIL ${pick(PLACES)} ET ${pick(PLACES)}`;
  const w = pick(WORDS[cpv4] ?? ['BÂTIMENT']);
  const s = pick(SURNAMES);
  // Individual entrepreneurs: the SIRENE name is the person's name.
  if (ei) return `${pick(FIRSTNAMES)} ${s}`;
  if (nat) return pick([`GROUPE ${s} CONSTRUCTION`, `${s} TRAVAUX PUBLICS FRANCE`, `${s} ET ASSOCIÉS BÂTIMENT`, `${w} ${pick(PLACES)} ${s}`, `SOCIÉTÉ ${s} ${w}`]);
  return pick([`${s} ${w}`, `SARL ${s} ET FILS`, `ENTREPRISE ${s}`, `${w} ${pick(PLACES)}`, `${s} ${w} ${pick(PLACES)}`, `SAS ${s} ${w}`, `ETS ${s}`, `${s} FRÈRES`]);
}
function firm({ home, nat = false, ei = false, wins } = {}) {
  firmSeq += 1;
  const cpv4 = nat ? pick(['4521', '4523', '4523', '4522']) : pick(TRADE_CPV4);
  const long = !nat && !ei && chance(0.03);
  let name;
  for (let k = 0; k < 20; k++) {
    name = firmName({ cpv4, nat, ei, long });
    if (!usedNames.has(name)) break;
  }
  usedNames.add(name);
  const f = {
    siren: pad(300000000 + firmSeq * 7919, 9),
    name,
    home,
    nat,
    cpv4,
    hidden: false,
    noname: false,
    wins: wins ?? (nat ? int(700, 2600) : ei ? int(3, 30) : Math.round(Math.exp(1.6 + rnd() * 3.9))),
    start: nat ? 2018 : int(2018, ei ? 2024 : 2022),
  };
  allFirms.push(f);
  return f;
}
const national = Array.from({ length: 30 }, () => firm({ home: pick(['69', '75', '92', '59', '44', '33', '13', '35', '31', '67']), nat: true }));
const poolOf = {};
const pool = (code) => (poolOf[code] ??= Array.from({ length: 28 }, () => firm({ home: code, ei: chance(0.12) })));

// Name shown in the tender files: hidden firms keep the raw cache value, firms without a name their SIREN.
const shownName = (f) => (f.hidden ? '[NON-DIFFUSIBLE]' : f.noname ? `SIREN ${f.siren}` : f.name);

function lotCount() {
  if (chance(0.5)) return 1;
  if (chance(0.035)) return int(16, 24);
  const r = rnd();
  return 2 + Math.floor(-Math.log(1 - r) * 4.4) % 13;
}

function makeEvidence(buyerWins) {
  return chance(0.15)
    ? []
    : Array.from({ length: int(1, 2) }, () => ({
        title: `${pick(WORKS)} ${pick(OBJECTS)}${chance(0.2) ? pick(TAILS) : ''}`,
        year: int(2019, 2026),
        same_buyer: buyerWins ? chance(0.6) : false,
      }));
}

// Favorites of a lot, plus ranks 6 to 10 (not shown on the tender page, shown on the firm pages).
function makeRanking(code, buyerKnown, cpv) {
  if (chance(0.035)) return [];
  const n = chance(0.07) ? int(1, 4) : 5;
  const cpv4 = cpv.slice(0, 4);
  const taken = new Set();
  // Bigger firms and firms of the lot's trade come up more often.
  const weight = (f) => Math.sqrt(f.wins) * (f.cpv4 === cpv4 ? 4 : 1);
  const draw = () => {
    for (;;) {
      const f = chance(0.08) ? pickWeighted(national, weight) : pickWeighted(pool(code), weight);
      if (!taken.has(f.siren)) {
        taken.add(f.siren);
        return f;
      }
    }
  };
  let p = 0.06 + rnd() * 0.39;
  const favs = [];
  for (let i = 0; i < n; i++) {
    const f = draw();
    if (i > 0) p = Math.max(0.02, p * (0.45 + rnd() * 0.5));
    const buyerWins = buyerKnown && chance(i === 0 ? 0.7 : 0.35) ? int(1, 9) : chance(0.2) ? null : 0;
    const reasons = chance(0.04)
      ? null
      : {
          buyer_wins: buyerWins,
          buyer_last_year: buyerWins ? int(2019, 2026) : null,
          dept_trade_wins: chance(0.1) ? null : int(0, Math.min(60, f.wins)),
          similar_wins: chance(0.1) ? null : int(0, Math.min(12, f.wins)),
          total_wins: f.wins,
        };
    favs.push({ f, p, reasons, evidence: makeEvidence(buyerWins) });
  }
  // Calibrated probabilities of the 5 favorites never sum above 1: cap the sum at 0.92.
  const sum = favs.reduce((s, x) => s + x.p, 0);
  const k = sum > 0.92 ? 0.92 / sum : 1;
  for (const x of favs) x.p = Math.max(0.02, Math.round(x.p * k * 1000) / 1000);
  // Ranks 6 to 10 sit below the last favorite.
  if (n === 5) {
    let q = favs[4].p;
    for (let i = 5; i < 10; i++) {
      q = Math.max(0.004, Math.round(q * (0.7 + rnd() * 0.25) * 1000) / 1000);
      const f = draw();
      const bw = buyerKnown && chance(0.25) ? int(1, 4) : 0;
      favs.push({
        f,
        p: q,
        reasons: {
          buyer_wins: bw,
          buyer_last_year: bw ? int(2019, 2026) : null,
          dept_trade_wins: chance(0.2) ? null : int(0, Math.min(30, f.wins)),
          similar_wins: chance(0.3) ? null : int(0, Math.min(6, f.wins)),
          total_wins: f.wins,
        },
        evidence: makeEvidence(bw),
        offPage: true,
      });
    }
  }
  return favs;
}

// ---------------------------------------------------------------------------------------------------------------
// Tenders, kept in memory: names are resolved at write time, once the hidden firm is chosen.

let seq = 120000;
const byDept = {};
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
    const lotDefs = shuffle(LOT_TITLES);
    const lots = [];
    if (nLots === 1) {
      const def = pick(LOT_TITLES);
      lots.push({ n: chance(0.6) ? 0 : 1, title: '', cpv: def[1], ranking: makeRanking(d.code, buyerKnown, def[1]) });
      if (lots[0].n === 1) lots[0].title = def[0];
    } else {
      for (let k = 0; k < nLots; k++) {
        const def = lotDefs[k % lotDefs.length];
        const t = k >= lotDefs.length ? `${def[0]} (tranche ${Math.floor(k / lotDefs.length) + 1})` : def[0];
        lots.push({ n: k + 1, title: chance(0.02) ? LONG_LOT : t, cpv: def[1], ranking: makeRanking(d.code, buyerKnown, def[1]) });
      }
    }
    for (const l of lots) {
      l.candidates = l.ranking.length ? int(140, 330) : 0;
      l.confidence = Math.round(l.ranking.filter((x) => !x.offPage).reduce((s, x) => s + x.p, 0) * 1000) / 1000;
    }
    lotsTotal += lots.length;
    const buyer = chance(0.04)
      ? { siren: pad(200000000 + int(0, 9999999), 9), name: `SYNDICAT INTERCOMMUNAL D'ÉNERGIE, D'EAU POTABLE ET D'ASSAINISSEMENT DES COMMUNES DE ${pick(COMMUNES)}` }
      : pick(buyerPool(d.code));
    tenders.push({
      id,
      title,
      buyer: buyer.name,
      buyer_siren: buyer.siren,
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
  byDept[d.code] = tenders;
}

// Appearances of every firm in the rankings.
const seen = new Map();
for (const [code, tenders] of Object.entries(byDept))
  for (const t of tenders)
    for (const l of t.lots)
      l.ranking.forEach((x, i) => {
        const list = seen.get(x.f.siren) ?? [];
        list.push({ code, t, l, i });
        seen.set(x.f.siren, list);
      });

// The special firms: one hidden and one without a name (both with open lots, in the Nord),
// one with no open lot, one too small to have competitors.
const nord = poolOf['59'].filter((f) => (seen.get(f.siren)?.length ?? 0) >= 3);
nord[0].hidden = true;
nord[1].noname = true;
const noOpen = firm({ home: '44', wins: 37 });
Object.assign(noOpen, { name: 'ATELIER LE GALL MENUISERIE', cpv4: '4542', start: 2019 });
poolOf['44'].push(noOpen);
const tiny = firm({ home: '35', ei: true, wins: 2 });
tiny.start = 2025;
poolOf['35'].push(tiny);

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
    do winner = chance(0.5) ? firm({ home: d.code, ei: chance(0.1) }) : pick(pool(d.code));
    while (favs.some((x) => x.siren === winner.siren));
  }
  const awarded = start + rnd() * (end - start);
  const multi = chance(0.45);
  cases.push({
    id: `26-${pad(int(1000, 99999), 5)}`,
    title: `${pick(WORKS)} ${pick(OBJECTS)}${chance(0.3) ? pick(TAILS) : ''}`,
    lot: multi ? `Lot ${int(1, 12)} : ${pick(LOT_TITLES)[0]}` : '',
    buyer: pick(buyerPool(d.code)).name,
    dept: d.code,
    published: iso(awarded - int(40, 120) * DAY),
    awarded: iso(awarded),
    favorites: favs.map((f) => ({ siren: f.siren, name: shownName(f) })),
    winner: { siren: winner.siren, name: shownName(winner) },
    rank,
  });
}
cases.sort((a, b) => b.awarded.localeCompare(a.awarded));

// ---------------------------------------------------------------------------------------------------------------
// Write the tender files.

rmSync(out, { recursive: true, force: true });
mkdirSync(resolve(out, 'dept'), { recursive: true });
mkdirSync(resolve(out, 'firm'), { recursive: true });

const index = [];
const deptMeta = [];
for (const d of DEPTS) {
  const tenders = byDept[d.code];
  if (!tenders) continue;
  const json = tenders.map((t) => ({
    ...t,
    lots: t.lots.map((l) => ({
      n: l.n,
      title: l.title,
      cpv: l.cpv,
      confidence: l.confidence,
      favorites: l.ranking
        .filter((x) => !x.offPage)
        .map((x) => ({ siren: x.f.siren, name: shownName(x.f), p: x.p, reasons: x.reasons, evidence: x.evidence })),
    })),
  }));
  writeFileSync(resolve(out, `dept/${d.code}.json`), JSON.stringify({ code: d.code, name: d.name, tenders: json }));
  deptMeta.push({ code: d.code, name: d.name, tenders: tenders.length, lots: tenders.reduce((s, t) => s + t.lots.length, 0) });
  for (const t of tenders) index.push({ id: t.id, dept: d.code, title: t.title, buyer: t.buyer, deadline: t.deadline, lots: t.lots.length });
}
index.sort((a, b) => a.deadline.localeCompare(b.deadline));
writeFileSync(resolve(out, 'tenders.json'), JSON.stringify(index));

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
const generatedAt = new Date(now).toISOString().replace(/\.\d+Z$/, 'Z');
const meta = {
  generated_at: generatedAt,
  notices_date: iso(now),
  history_until: iso(HISTORY_UNTIL),
  open_tenders: total,
  open_lots: lotsTotal,
  departments: deptMeta,
  model: { test_queries: N, test_period: '2026', top1: summary.top1, top5: summary.top5, top10: summary.top10, incumbent_top5: 0.197, recall: 0.791, firms: 51483, contracts: 617372 },
  sample: true,
};
writeFileSync(resolve(out, 'meta.json'), JSON.stringify(meta));

// ---------------------------------------------------------------------------------------------------------------
// Firm profiles.

// Splits n into integer parts proportional to the weights.
function split(n, weights) {
  const sum = weights.reduce((a, b) => a + b, 0) || 1;
  const raw = weights.map((w) => (n * w) / sum);
  const parts = raw.map(Math.floor);
  let left = n - parts.reduce((a, b) => a + b, 0);
  const order = raw.map((x, i) => [x - Math.floor(x), i]).sort((a, b) => b[0] - a[0]);
  for (let k = 0; left > 0; k = (k + 1) % order.length, left--) parts[order[k][1]] += 1;
  return parts;
}
const dateIn = (from, to) => iso(from + rnd() * Math.max(0, to - from));
const yearStart = (y) => Date.UTC(y, 0, 1);

const profiles = new Map();
function profileOf(f) {
  if (profiles.has(f.siren)) return profiles.get(f.siren);
  const years = [];
  const weights = [];
  for (let y = 2018; y <= RUN_YEAR; y++) {
    weights.push(y < f.start ? 0 : (0.55 + rnd()) * (1 + (y - f.start) * 0.08) * (y === RUN_YEAR ? 0.92 : 1));
    years.push(y);
  }
  const perYear = split(f.wins, weights);
  const yrs = years.map((year, i) => ({ year, wins: perYear[i] }));
  const w = (y) => yrs.find((x) => x.year === y)?.wins ?? 0;
  const wins24 = w(RUN_YEAR) + w(RUN_YEAR - 1) + Math.round(w(RUN_YEAR - 2) * 0.03);
  const wins36 = w(RUN_YEAR) + w(RUN_YEAR - 1) + w(RUN_YEAR - 2);
  const firstYear = yrs.find((x) => x.wins > 0)?.year ?? f.start;
  const lastYear = [...yrs].reverse().find((x) => x.wins > 0)?.year ?? RUN_YEAR;
  const first = dateIn(yearStart(firstYear), Math.min(yearStart(firstYear + 1) - DAY, HISTORY_UNTIL));
  const last = lastYear === RUN_YEAR ? dateIn(HISTORY_UNTIL - 50 * DAY, HISTORY_UNTIL) : dateIn(yearStart(lastYear), yearStart(lastYear + 1) - DAY);

  // Departments: the base, then the nearest ones.
  const nDepts = f.nat ? int(35, 88) : f.wins < 8 ? int(1, 2) : int(2, Math.min(9, 2 + Math.floor(f.wins / 25)));
  const codes = [f.home, ...nearOf(f.home).slice(0, nDepts - 1)];
  if (f.nat) for (const extra of ['971', '974', '972']) if (chance(0.5)) codes.push(extra);
  const dw = codes.map((_, i) => (i === 0 ? (f.nat ? 4 : 10 + rnd() * 20) : ((f.nat ? 3 : 2) / (1 + i * (f.nat ? 0.12 : 0.9))) * (0.4 + rnd())));
  const dParts = split(f.wins, dw);
  const depts = codes.map((code, i) => ({ code, wins: dParts[i] })).filter((d) => d.wins > 0).sort((a, b) => b.wins - a.wins);

  // Trades: the main one, then a few others.
  const others = shuffle(Object.keys(CPV4).filter((c) => c !== f.cpv4)).slice(0, f.wins < 5 ? 0 : int(1, 5));
  const tw = [f.cpv4, ...others].map((_, i) => (i === 0 ? 3 + rnd() * 5 : (1 / (1 + i * 0.6)) * (0.3 + rnd())));
  const tParts = split(f.wins, tw);
  const trades = [f.cpv4, ...others]
    .map((cpv4, i) => ({ cpv4, label: CPV4[cpv4], wins: tParts[i], share: round2(tParts[i] / f.wins) }))
    .filter((t) => t.wins > 0)
    .sort((a, b) => b.wins - a.wins)
    .slice(0, 6);

  // Buyers: from the pools of its first departments.
  const bpool = [...buyerPool(depts[0]?.code ?? f.home), ...(depts[1] ? buyerPool(depts[1].code).slice(0, 4) : [])];
  const nb = Math.min(8, bpool.length, Math.max(1, Math.round(Math.sqrt(f.wins) * 1.3)));
  const chosen = shuffle(bpool).slice(0, nb);
  const bParts = split(Math.max(nb, Math.round(f.wins * (0.25 + rnd() * 0.35))), chosen.map((_, i) => 1 / (1 + i * 0.7)));
  const buyers = chosen
    .map((b, i) => ({
      siren: b.siren,
      // One buyer without a name somewhere, to see the fallback.
      name: f === nord[2] && i === 1 ? '' : b.name,
      wins: Math.max(1, bParts[i]),
      last: dateIn(HISTORY_UNTIL - 900 * DAY, HISTORY_UNTIL),
    }))
    .sort((a, b) => b.wins - a.wins);

  const p = {
    wins: f.wins,
    wins_24m: wins24,
    wins36,
    first,
    last,
    main_dept: f.home,
    years: yrs,
    depts,
    trades,
    buyers,
    partners: [],
    amount_median:
      f.wins < 3 ? null : Math.round((['4523', '4522', '4511'].includes(f.cpv4) ? 60 + rnd() * 400 : 25 + rnd() * 160) * (f.nat ? 2.5 : 1)) * 1000,
  };
  profiles.set(f.siren, p);
  return p;
}

// Driver shares from the facts: the families with something to say weigh more, as SHAP would.
function driversOf(facts) {
  if (chance(0.04)) return [];
  const w = {
    text: (facts.similar_wins ? 0.6 + facts.similar_wins * 0.12 : 0.15) * (0.6 + rnd()),
    buyer: (facts.buyer_wins ? 0.8 + facts.buyer_wins * 0.2 : chance(0.2) ? 0.2 : 0) * (0.6 + rnd()),
    local: (facts.dept_trade_wins ? 0.4 + Math.log1p(facts.dept_trade_wins) * 0.15 : 0.1) * (0.6 + rnd()),
    profile: (0.15 + (facts.trade_share ?? 0) * 0.5) * (0.6 + rnd()),
  };
  const sum = Object.values(w).reduce((a, b) => a + b, 0);
  return Object.entries(w)
    .map(([family, x]) => ({ family, share: round2(x / sum) }))
    .filter((d) => d.share >= 0.05)
    .sort((a, b) => b.share - a.share);
}

const nz = (v) => (v == null || v === 0 ? null : v);
function openOf(f) {
  const prof = profileOf(f);
  const main = prof.trades[0];
  const app = seen.get(f.siren) ?? [];
  const lots = app.map(({ code, t, l, i }) => {
    const x = l.ranking[i];
    const r = x.reasons ?? {};
    const trade = prof.trades.find((tr) => tr.cpv4 === l.cpv.slice(0, 4));
    const facts = {
      buyer_wins: nz(r.buyer_wins),
      buyer_last_year: nz(r.buyer_wins) ? nz(r.buyer_last_year) : null,
      dept_trade_wins: nz(r.dept_trade_wins),
      region_trade_wins: nz(r.dept_trade_wins) ? r.dept_trade_wins + int(0, 40) : chance(0.5) ? int(1, 25) : null,
      similar_wins: nz(r.similar_wins),
      trade_share: trade ? trade.share : chance(0.5) || !main ? null : round2(main.share * 0.2) || null,
      total_wins: f.wins,
    };
    return {
      tender: t.id,
      lot: l.n,
      title: t.title,
      lot_title: l.title,
      buyer: t.buyer,
      dept: code,
      published: t.published,
      deadline: t.deadline,
      p: x.p,
      rank: i + 1,
      candidates: l.candidates,
      // The firms just above, nearest first; "" for a hidden firm.
      ahead: [i - 1, i - 2]
        .filter((k) => k >= 0)
        .map((k) => ({ siren: l.ranking[k].f.siren, name: l.ranking[k].f.hidden ? '' : shownName(l.ranking[k].f), p: l.ranking[k].p })),
      drivers: driversOf(facts),
      facts,
      evidence: x.evidence.slice(0, 2),
    };
  });
  lots.sort((a, b) => b.p - a.p);
  return {
    candidate: lots.length ? lots.length + int(4, 140) : 0,
    top10: lots.length,
    top1: lots.filter((l) => l.rank === 1).length,
    lots: lots.slice(0, 10),
  };
}

const opens = new Map(allFirms.map((f) => [f.siren, openOf(f)]));
const bySiren = new Map(allFirms.map((f) => [f.siren, f]));

// Partners: co-contractors from the same pool, both directions.
for (const f of allFirms) {
  if (f.wins < 6 || chance(0.35)) continue;
  const mates = (poolOf[f.home] ?? []).filter((g) => g !== f && !g.hidden && g.cpv4 !== f.cpv4);
  const pf = profileOf(f);
  for (const g of shuffle(mates).slice(0, Math.min(int(1, 5), mates.length))) {
    if (pf.partners.length >= 5 || pf.partners.some((x) => x.siren === g.siren)) continue;
    const together = int(1, Math.max(1, Math.min(14, Math.floor(f.wins / 4))));
    pf.partners.push({ siren: g.siren, name: g.noname ? '' : g.name, together });
    const pg = profileOf(g);
    if (pg.partners.length < 5 && !f.hidden && !pg.partners.some((x) => x.siren === f.siren))
      pg.partners.push({ siren: f.siren, name: f.noname ? '' : f.name, together });
  }
}
for (const p of profiles.values()) p.partners.sort((a, b) => b.together - a.together);

// Competitors: firms met in the same rankings first, then the same pool and trade.
function competitorsOf(f) {
  const pf = profileOf(f);
  if (pf.wins36 < 3) return [];
  const mine = seen.get(f.siren) ?? [];
  const met = new Map();
  for (const { l, i } of mine)
    l.ranking.forEach((x, k) => {
      if (k !== i) met.set(x.f.siren, (met.get(x.f.siren) ?? 0) + 1);
    });
  for (const g of poolOf[f.home] ?? []) if (g !== f && g.cpv4 === f.cpv4) met.set(g.siren, (met.get(g.siren) ?? 0) + 1.5);
  const cands = [...met.entries()]
    .map(([siren, n]) => ({ g: bySiren.get(siren), n: n * (0.5 + rnd()) }))
    .filter((c) => c.g && !c.g.hidden && profileOf(c.g).wins36 >= 2)
    .sort((a, b) => b.n - a.n);
  const k = chance(0.1) ? int(0, 2) : int(3, 6);
  let s = 0.22 + rnd() * 0.4;
  return cands.slice(0, k).map(({ g }, idx) => {
    if (idx > 0) s = Math.max(0.05, s * (0.72 + rnd() * 0.22));
    const pg = profileOf(g);
    const common = pf.buyers.filter((b) => pg.buyers.some((c) => c.siren === b.siren));
    const shared = common.length ? common : pf.buyers.slice(0, int(1, 2));
    const buyers = shared
      .map((b) => ({ siren: b.siren, name: b.name, you: Math.max(1, Math.min(b.wins, int(1, 6))), them: int(1, 9) }))
      .sort((a, b) => Math.min(b.you, b.them) - Math.min(a.you, a.them))
      .slice(0, 2);
    const trade = pf.trades.find((t) => pg.trades.some((u) => u.cpv4 === t.cpv4)) ?? pf.trades[0];
    const markets = [{ dept: f.home, cpv4: trade.cpv4, label: trade.label, you: Math.max(1, Math.min(trade.wins, int(2, 30))), them: int(2, 45) }];
    if (pf.depts[1] && chance(0.5)) markets.push({ dept: pf.depts[1].code, cpv4: trade.cpv4, label: trade.label, you: int(1, 8), them: int(1, 20) });
    // Open lots where g is ranked above f, both in their top 10.
    let ahead = 0;
    for (const { l, i } of mine) {
      const j = l.ranking.findIndex((x) => x.f === g);
      if (j >= 0 && j < i) ahead += 1;
    }
    return {
      siren: g.siren,
      name: g.noname ? '' : g.name,
      strength: round2(s),
      wins_36m: pg.wins36,
      shared_buyers: Math.max(buyers.length, common.length + (chance(0.4) ? int(1, 6) : 0)),
      buyers,
      markets: markets.sort((a, b) => Math.min(b.you, b.them) - Math.min(a.you, a.them)),
      ahead_open: ahead,
      example:
        chance(0.12) || !buyers.length
          ? null
          : { title: `${pick(WORKS)} ${pick(OBJECTS)}`, year: int(RUN_YEAR - 2, RUN_YEAR), buyer: buyers[0].name },
    };
  });
}

let firmBytes = 0;
for (const f of allFirms) {
  const { wins36, ...profile } = profileOf(f);
  const file = {
    siren: f.siren,
    name: f.hidden || f.noname ? '' : f.name,
    hidden: f.hidden,
    generated_at: generatedAt,
    history_until: iso(HISTORY_UNTIL),
    profile,
    open: opens.get(f.siren),
    competitors: competitorsOf(f),
  };
  const s = JSON.stringify(file);
  firmBytes += s.length;
  writeFileSync(resolve(out, `firm/${f.siren}.json`), s);
}

const rows = allFirms
  .filter((f) => !f.hidden)
  .map((f) => {
    const o = opens.get(f.siren);
    return [f.siren, f.noname ? '' : f.name, f.home, f.wins, o.top10, o.top1];
  });
if (PAD_FIRMS) {
  for (let k = rows.length; k < 51483; k++) {
    rows.push([pad(800000000 + k * 13, 9), firmName({ cpv4: pick(TRADE_CPV4), ei: chance(0.2) }), pick(DEPTS).code, Math.max(1, Math.round(Math.exp(rnd() * 4))), 0, 0]);
  }
}
rows.sort((a, b) => b[3] - a[3] || a[0].localeCompare(b[0]));
const firmsJson = JSON.stringify({ generated_at: generatedAt, fields: ['siren', 'name', 'dept', 'wins', 'top10', 'top1'], rows });
writeFileSync(resolve(out, 'firms.json'), firmsJson);

const single = index.filter((t) => t.lots === 1).length;
console.log(`sample data in ${out}: ${total} tenders, ${lotsTotal} lots, ${deptMeta.length} departments with tenders, ` +
  `${Math.round((100 * single) / total)} % single-lot, ${index.filter((t) => t.lots > 15).length} with more than 15 lots; ` +
  `scoreboard top5 ${summary.top5}, absent ${share((c) => c.rank === null)}`);
console.log(`firms: ${allFirms.length} files (${Math.round(firmBytes / 1e6)} MB), firms.json ${rows.length} rows (${Math.round(firmsJson.length / 1e3)} kB); ` +
  `biggest ${rows[0][0]} ${rows[0][1]}; hidden ${nord[0].siren}; no name ${nord[1].siren}; no open lot ${noOpen.siren}; too small ${tiny.siren}`);
