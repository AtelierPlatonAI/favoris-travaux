// Site text, taken from COPY.md. Values in braces come from the JSON files.
import { NBSP, NNBSP, int, pct, plural } from './format';
import type { Reasons } from './types';

export const SITE_NAME = 'Favoris travaux';

export const copy = {
  nav: { map: 'Carte', verification: 'Vérification', method: 'Méthode', atelier: 'atelier-platon.ai' },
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
  footer:
    "Données publiques\u00a0: BOAMP et données essentielles de la commande publique. Un favori n'est pas un gagnant. Mis à jour chaque nuit.",
};

// Reason lines, only for values that are neither null nor zero.
export function reasonLines(r: Reasons | null): string[] {
  if (!r) return [];
  const out: string[] = [];
  const pos = (v: number | null): v is number => v != null && v > 0;
  if (pos(r.buyer_wins)) {
    const base = `${int(r.buyer_wins)} ${plural(r.buyer_wins, 'marché gagné', 'marchés gagnés')} chez cet acheteur`;
    out.push(pos(r.buyer_last_year) ? `${base}, ${r.buyer_wins > 1 ? 'le dernier' : ''} en ${r.buyer_last_year}`.replace(',  en', ', en') : base);
  }
  if (pos(r.dept_trade_wins)) out.push(`${int(r.dept_trade_wins)} ${plural(r.dept_trade_wins, 'marché', 'marchés')} de ce métier dans le département`);
  if (pos(r.similar_wins)) out.push(`${int(r.similar_wins)} ${plural(r.similar_wins, 'marché', 'marchés')} aux intitulés proches dans le département`);
  if (pos(r.total_wins)) out.push(`${int(r.total_wins)} ${plural(r.total_wins, 'marché gagné', 'marchés gagnés')} au total`);
  return out;
}
