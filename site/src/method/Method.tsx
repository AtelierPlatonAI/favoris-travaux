import type { ReactNode } from 'react';
import { int, NBSP, NNBSP, pct } from '../lib/format';
import type { Meta } from '../lib/types';
import { copy } from '../lib/copy';
import { ATELIER_URL } from '../components/Header';

const N = ({ children }: { children: ReactNode }) => <span className="num">{children}</span>;

// Text of COPY.md, section "Méthode". Numbers come from meta.json.
export function Method({ meta }: { meta: Meta | null }) {
  const m = meta?.model;
  const v = (x: number | undefined, f: (n: number) => string = int) => (x == null ? '…' : f(x));
  const p = (x: number | undefined) => (x == null ? '…' : `${pct(x)}${NNBSP}%`);
  return (
    <article className="wrap method">
      <h1 className="display">Méthode</h1>

      <section>
        <h2>D'où viennent les données</h2>
        <p>
          Deux sources publiques. Les avis d'appel d'offres viennent du BOAMP. Les marchés attribués viennent des données essentielles de
          la commande publique, publiées par le ministère de l'Économie{NBSP}: <N>{v(m?.contracts)}</N> marchés de travaux depuis{' '}
          <N>2018</N>, <N>{v(m?.firms)}</N> entreprises.
        </p>
      </section>

      <section>
        <h2>Comment ça marche</h2>
        <p>
          Pour chaque appel d'offres, on dresse d'abord une liste d'environ <N>260</N> entreprises candidates{NBSP}: celles qui ont déjà
          travaillé pour l'acheteur, les plus actives du département dans ce métier, et celles qui ont gagné des marchés aux intitulés
          proches. Un modèle les classe ensuite. Il a appris sur les marchés de <N>2024</N> et <N>2025</N>, puis il a été testé sur ceux
          de <N>2026</N>.
        </p>
      </section>

      <section>
        <h2>Ce que ça vaut</h2>
        <p>
          Sur <N>{v(m?.test_queries)}</N> appels d'offres de <N>2026</N>, le gagnant est dans les 5 favoris dans <N>{p(m?.top5)}</N> des
          cas. Le premier favori gagne dans <N>{p(m?.top1)}</N> des cas. Pour chacun, le modèle n'a eu que les données publiques au
          moment où l'avis est paru. Un favori n'est pas un gagnant{NBSP}: dans près de deux cas sur trois, c'est une autre entreprise qui
          l'emporte.
        </p>
        <p>
          <a href="#/verification" className="link-arrow">
            Voir la vérification
          </a>
        </p>
      </section>

      <section>
        <h2>Pages entreprise</h2>
        <p>
          Pour chaque entreprise, on cherche les lots ouverts qui ressemblent aux marchés qu'elle a déjà gagnés, dans ses départements et
          ceux d'à côté. «{NBSP}Son métier{NBSP}» mesure cette ressemblance, d'après l'intitulé et le type de travaux. Ce n'est pas une
          chance de gagner. «{NBSP}Si elle répond{NBSP}» part du nombre d'offres attendu sur le lot{NBSP}: si on en attend 5, c'est
          environ 1 chance sur{NBSP}5, comme si toutes se valaient. L'ordre de la liste tient aussi compte de la distance et des
          acheteurs qu'elle connaît.
        </p>
      </section>

      <section>
        <h2>Les limites</h2>
        <ul className="limits">
          <li>travaux uniquement</li>
          <li>seulement les appels d'offres publiés au BOAMP, qui ne les porte pas tous</li>
          <li>tous les acheteurs ne déclarent pas leurs marchés, donc il manque des victoires dans l'historique</li>
          <li>on ne sait jamais qui a perdu{NBSP}: seuls les gagnants sont publiés</li>
          <li>une entreprise qui n'a jamais gagné de marché public ne peut pas apparaître</li>
        </ul>
      </section>

      <section className="method-author">
        <h2>Qui a fait ça</h2>
        <p>
          Thomas Bourgeois, atelier-platon.ai. Je construis ce genre d'outil à la demande, branché sur vos données{NBSP}: vos anciennes
          offres, vos résultats, votre plan de charge. Il travaille jour et nuit et vous signale les appels d'offres où vous êtes bien
          placé.
        </p>
        <p>
          <a href={ATELIER_URL} className="btn" rel="noopener">
            {copy.nav.atelier}
            <span aria-hidden="true">→</span>
          </a>
        </p>
      </section>
    </article>
  );
}
