// Site text, taken from COPY.md. Values in braces come from the JSON files.
import { NBSP, NNBSP, int, pct, plural, sirenLabel } from './format';
import type { Reasons } from './types';

export const SITE_NAME = 'Favoris travaux';

// Units of figures shown on their own elsewhere (a table cell, a screen reader label).
const leadersUnit = (n: number): string => plural(n, 'lot où elle est en tête', 'lots où elle est en tête');
// "7 marchés gagnés chez cet acheteur, le dernier en 2024".
const buyerWinsLine = (n: number, last: number | null): string =>
  `${int(n)} ${plural(n, 'marché gagné', 'marchés gagnés')} chez cet acheteur${last ? `, ${n > 1 ? 'le dernier ' : ''}en ${last}` : ''}`;
const togetherUnit = (n: number): string => plural(n, 'marché ensemble', 'marchés ensemble');

export const copy = {
  nav: { map: 'Carte', firms: 'Entreprises', verification: 'Vérification', method: 'Méthode', atelier: 'atelier-platon.ai' },
  sample: "DONNÉES D'EXEMPLE",
  atelier: { tool: 'Un outil' },
  // Short interface labels: the drawing sheets (planches), their title blocks and keys.
  planche: {
    nomenclature: 'Nomenclature',
    sortedBy: "Trié par nombre d'avis",
    drawing: 'Dessin',
    drawingMap: "Appels d'offres ouverts",
    notices: 'Avis',
    lots: 'Lots',
    survey: 'Relevé',
    source: 'Source',
    sourceValue: 'BOAMP',
    idf: 'Paris et petite couronne',
    idfShort: 'Paris',
    none: 'Aucun',
    drawingTiling: 'Vérification 2026',
    cases: 'Cas',
    found: 'Trouvés',
    outside: 'Hors des 5',
    absent: 'Absents',
    period: 'Période',
    keyFound: 'Trouvé, dans les 5 favoris',
    keyOutside: 'Gagnant hors des 5 favoris',
    awarded: (from: string, to: string) => `Attribués du ${from} au ${to}`,
  },
  worth: { label: 'Ce que ça vaut' },
  winnerChip: 'gagnant',
  awardedOn: 'Attribué le',
  searchLabel: 'Recherche',
  sortLabel: 'Tri',
  home: {
    title: "Qui est favori pour chaque appel d'offres de travaux\u00a0?",
    subtitle: (contracts: number) =>
      `Pour chaque appel d'offres de travaux ouvert au BOAMP, voici les 5 entreprises les mieux placées, d'après ${int(contracts)} marchés déjà attribués.`,
    honesty: (top5: number, incumbent: number) =>
      `Le gagnant est parmi nos 5 favoris un peu plus d'une fois sur trois (${pct(top5)}${NNBSP}%). En regardant seulement qui a déjà travaillé pour l'acheteur, c'est moins d'une fois sur cinq (${pct(incumbent)}${NNBSP}%).`,
    honestyLink: 'Voir la vérification',
    legend: "Appels d'offres ouverts par département",
    search: "Chercher un acheteur, une ville, un mot de l'intitulé",
  },
  dept: {
    title: (name: string, n: number) =>
      `${name}${NBSP}: ${n ? `${int(n)} ${plural(n, "appel d'offres ouvert", "appels d'offres ouverts")}` : "aucun appel d'offres ouvert"}`,
    sortDeadline: 'Date limite',
    sortPublished: 'Publication',
    empty: "Aucun appel d'offres de travaux ouvert au BOAMP dans ce département aujourd'hui.",
  },
  tender: {
    buyer: "Maître d'ouvrage",
    deadline: 'Date limite',
    closed: 'Clos depuis le',
    published: 'Publié le',
    procedure: 'Procédure',
    lot: 'Lot',
    boamp: "Voir l'avis au BOAMP",
    moreFavorites: (n: number) => `+ ${n} ${plural(n, 'autre favori', 'autres favoris')}`,
    fold: 'Replier',
    moreLots: (n: number) => `Voir ${plural(n, "l'autre lot", `les ${n} autres lots`)}`,
    favorites: 'Les 5 favoris',
    confidence: 'Chance que le gagnant soit parmi ces 5',
    evidence: (title: string, year: number | null) => `Déjà gagné${NBSP}: «${NBSP}${title}${NBSP}»${year ? ` (${year})` : ''}`,
    sameBuyer: 'chez cet acheteur',
    unknownBuyer: "Cet acheteur n'a aucun marché dans l'historique. Le classement s'appuie seulement sur le département, le métier et l'intitulé.",
    untitled: "Appel d'offres sans intitulé",
    noFavorite: "Pas assez d'historique pour proposer des favoris.",
  },
  verification: {
    title: 'On vérifie',
    subtitle: (n: number) =>
      `${int(n)} appels d'offres de 2026 dont on connaît maintenant le gagnant. Le modèle ne les avait jamais vus.`,
    bigCaption: 'le gagnant était parmi nos 5 favoris',
    top1: 'Premier favori gagnant',
    top10: 'Gagnant dans les 10 premiers',
    incumbent: "En regardant seulement qui a déjà travaillé pour l'acheteur",
    legend: "Chaque carré est un appel d'offres. En blanc\u00a0: le gagnant était dans les 5 favoris. Cliquez pour voir le détail.",
    ours: 'Nos 5 favoris',
    winner: 'Le gagnant',
    found: (rank: number) => `Trouvé, en position ${rank}`,
    missed: (rank: number) => `Gagnant hors des 5 favoris (position ${rank})`,
    absent: 'Gagnant absent de notre liste',
    filters: { all: 'Tous', found: 'Trouvés', missed: 'Manqués' },
  },
  // #/entreprises (COPY.md, "Recherche d'entreprise").
  firms: {
    // The mark carries the yellow underline.
    title: { before: 'Où votre entreprise est-elle ', mark: 'bien placée', after: '\u00a0?' },
    subtitle: (n: number) =>
      `Cherchez une entreprise parmi les ${int(n)} qui ont gagné un marché public de travaux depuis 2018. Pour chacune\u00a0: les lots ouverts dans son métier, et ses principaux concurrents.`,
    field: "Nom de l'entreprise ou SIREN",
    wins: (n: number) => `${int(n)} ${plural(n, 'marché', 'marchés')}`,
    match: (n: number) => `${int(n)} ${plural(n, 'lot ouvert', 'lots ouverts')} dans son métier`,
    count: (n: number) => `${int(n)} ${plural(n, 'entreprise', 'entreprises')}`,
    none: "Aucune entreprise trouvée. Le site ne connaît que celles qui ont déjà gagné un marché public de travaux.",
    leaders: "Premières favorites aujourd'hui",
    leadersUnit,
    leadersN: (n: number) => `${int(n)} ${leadersUnit(n)}`,
    leadersHead: { rank: 'Rang', name: 'Entreprise', dept: 'Département', top1: 'Lots en tête' },
    loading: 'Chargement de la liste des entreprises.',
  },
  // #/entreprise/<siren> (COPY.md, "Page d'une entreprise").
  firm: {
    label: 'Entreprise',
    siren: (s: string) => `SIREN ${sirenLabel(s)}`,
    lede: (wins: number, wins24: number) =>
      `${int(wins)} ${plural(wins, 'marché public de travaux gagné', 'marchés publics de travaux gagnés')} depuis 2018, dont ${wins24 ? int(wins24) : 'aucun'} ces deux dernières années.`,
    // The figure before this text carries the yellow underline.
    ledeMatch: (n: number) => plural(n, "lot ouvert autour de ses départements correspond à son métier.", "lots ouverts autour de ses départements correspondent à son métier."),
    ledeNone: "Aucun lot ouvert autour de ses départements ne correspond à son métier.",
    hiddenTitle: 'Entreprise non diffusible',
    hiddenText: "Cette entreprise a demandé que son identité ne soit pas diffusée. Le site montre seulement ses marchés.",
    noName: (s: string) => `SIREN ${sirenLabel(s)}`,
    unknownTitle: 'Entreprise introuvable',
    unknown:
      "Aucune entreprise avec ce SIREN dans notre historique. Le site ne connaît que les entreprises qui ont déjà gagné un marché public de travaux depuis 2018.",
    unknownLink: 'Chercher une entreprise',
    loading: "Chargement de la page de l'entreprise.",
    buyerNoName: (s: string) => `Acheteur public (SIREN ${sirenLabel(s)})`,
    planche: {
      legend: 'Marchés gagnés par département',
      drawing: 'Dessin',
      wins: 'Marchés',
      depts: 'Départements',
      first: 'Premier',
      last: 'Dernier',
      source: 'Source',
      sourceValue: 'DECP',
      sortedBy: 'Trié par marchés gagnés',
      more: (n: number) => `+ ${int(n)} ${plural(n, 'autre département', 'autres départements')}`,
      tip: (n: number) => (n ? `${int(n)} ${plural(n, 'marché gagné', 'marchés gagnés')}` : 'Aucun marché gagné'),
      // Wins without any department in the data: no classes, no "Aucun marché gagné".
      deptUnknown: 'Les données ne précisent pas le département de ses marchés.',
    },
    match: {
      title: 'Les lots ouverts dans son métier',
      subtitle: (total: number, written: number) => {
        if (total === 1) return "1 lot ouvert autour de ses départements ressemble aux marchés qu'elle gagne.";
        const all = `${int(total)} lots ouverts autour de ses départements ressemblent aux marchés qu'elle gagne.`;
        const cut = total > written ? ` Voici ${plural(written, 'le premier', `les ${int(written)} premiers`)}.` : '';
        return `${all}${cut} En premier, ceux qui sont aussi les plus proches de ses habitudes.`;
      },
      trade: 'Son métier',
      ifBids: 'Si elle répond',
      odds: (n: number) => (n > 1 ? `environ 1 chance sur${NBSP}${int(n)}` : 'seule offre attendue'),
      bids: (n: number) => `${int(n)} offres attendues en moyenne`,
      areaLabel: 'Secteur',
      area: (wins: number, near: string) =>
        wins > 0
          ? `${int(wins)} ${plural(wins, 'marché gagné', 'marchés gagnés')} dans le département`
          : `Nouveau département pour elle${near ? `, le plus proche où elle a gagné${NBSP}: ${near}` : ''}`,
      buyerLabel: 'Acheteur',
      buyer: buyerWinsLine,
      wonLabel: 'Déjà gagné',
      more: (n: number) => `Voir ${plural(n, "l'autre", `les ${n} autres`)}`,
      fold: 'Replier',
      note: `«${NBSP}Son métier${NBSP}» dit à quel point le lot ressemble aux marchés qu'elle a gagnés, ce n'est pas une chance de gagner. «${NBSP}Si elle répond${NBSP}» est une moyenne${NBSP}: 1 divisé par le nombre d'offres attendu.`,
      empty: "Aucun lot ouvert autour de ses départements ne ressemble assez aux marchés qu'elle gagne. La liste change chaque nuit.",
      lotUnique: 'Lot unique',
    },
    competitors: {
      title: 'Ses principaux concurrents',
      subtitle:
        "Les entreprises qui gagnent sur le même terrain qu'elle depuis 3 ans\u00a0: chez les mêmes acheteurs, dans les mêmes métiers et les mêmes départements.",
      card: (i: number) => `Concurrent ${i}`,
      strength: 'Terrain commun',
      example: 'Dernier marché gagné chez un acheteur commun',
      empty: 'Pas assez de marchés ces 3 dernières années pour lui trouver des concurrents.',
      aheadOpen: (n: number) => `Devant elle sur ${int(n)} ${plural(n, 'lot ouvert', 'lots ouverts')}`,
      market: (label: string, dept: string, code: string) => `Même métier${NBSP}: ${label} dans le département ${dept} (${code})`,
    },
    history: {
      title: 'Son historique',
      years: 'Marchés par année',
      current: 'en cours',
      trades: 'Métiers',
      buyers: 'Acheteurs fidèles',
      partners: 'Groupements',
      winsHead: 'Marchés',
      togetherHead: 'Ensemble',
      buyerLast: (d: string) => `le dernier le ${d}`,
      togetherUnit,
      together: (n: number) => `${int(n)} ${togetherUnit(n)}`,
      empty: 'Aucun',
      median: 'Montant médian de ses marchés',
      noPartner: 'Aucun marché en groupement.',
    },
    end: {
      title: "Ce que le site sait d'elle",
      text: "les marchés publics de travaux qu'elle a gagnés depuis 2018, quand l'acheteur les a déclarés. Ni ses offres perdues, ni ses prix.",
      call: "Avec vos propres données (offres perdues, prix, plan de charge), je peux construire pour vous un outil qui signale chaque matin les appels d'offres où vous êtes bien placé.",
    },
  },
  footer:
    "Données publiques\u00a0: BOAMP et données essentielles de la commande publique. Un favori n'est pas un gagnant. Mis à jour chaque nuit.",
};

// Reason lines, only for values that are neither null nor zero.
export function reasonLines(r: Reasons | null): string[] {
  if (!r) return [];
  const out: string[] = [];
  const pos = (v: number | null): v is number => v != null && v > 0;
  if (pos(r.buyer_wins)) out.push(buyerWinsLine(r.buyer_wins, r.buyer_last_year));
  if (pos(r.dept_trade_wins)) out.push(`${int(r.dept_trade_wins)} ${plural(r.dept_trade_wins, 'marché', 'marchés')} de ce métier dans le département`);
  if (pos(r.similar_wins)) out.push(`${int(r.similar_wins)} ${plural(r.similar_wins, 'marché', 'marchés')} aux intitulés proches dans le département`);
  if (pos(r.total_wins)) out.push(`${int(r.total_wins)} ${plural(r.total_wins, 'marché gagné', 'marchés gagnés')} au total`);
  return out;
}

// Competitor line about shared buyers. `names` are display names of at most 2 of them.
export function sharedBuyersLine(n: number, names: string[]): string {
  if (n <= 0 || !names.length) return '';
  if (n === 1) return `1 acheteur en commun${NBSP}: ${names[0]}`;
  const list = names.length > 1 ? `${names[0]} et ${names[1]}` : names[0];
  return `${int(n)} acheteurs en commun, dont ${list}`;
}
