import { copy } from '../lib/copy';
import { HIDDEN_NAME } from '../lib/data';
import { day } from '../lib/format';
import type { ScoreCase } from '../lib/types';
import { MAP_NAMES } from '../home/FranceMap';
import { statusOf, statusText } from './Tiling';
import { FirmName } from '../components/FirmName';

interface Props {
  c: ScoreCase;
  onPrev: () => void;
  onNext: () => void;
  position: string | null;
}

export function CasePanel({ c, onPrev, onNext, position }: Props) {
  const status = statusOf(c);
  const winnerSiren = c.winner?.siren;
  return (
    <article className="fiche case" aria-labelledby="cas-titre">
      <header className="fiche-head">
        <div className="fh-buyer">
          <span className="cote">{copy.tender.buyer}</span>
          <span className="fh-name">{c.buyer || 'Acheteur non précisé'}</span>
        </div>
        <div className="fh-date-cell">
          <span className="cote">{copy.awardedOn}</span>
          <span className="fh-date">
            <time dateTime={c.awarded}>{day(c.awarded)}</time>
          </span>
        </div>
      </header>
      <div className="fiche-body" aria-live="polite">
        <h2 className="t-title" id="cas-titre">
          {c.title || copy.tender.untitled}
        </h2>
        <p className="t-meta">
          {c.lot && <span>{c.lot}</span>}
          {c.dept && (
            <span>
              {MAP_NAMES[c.dept] ?? 'Département'} <span className="num">{c.dept}</span>
            </span>
          )}
          {c.published && (
            <span>
              {copy.tender.published} {day(c.published)}
            </span>
          )}
          {c.id && <span className="num">Avis {c.id}</span>}
        </p>
        <p className={`case-status st-${status}`}>{statusText(c)}</p>
      </div>
      <div className="case-cols">
        <section>
          <h3 className="cote">{copy.verification.ours}</h3>
          {c.favorites.length ? (
            <ol className="case-favs">
              {c.favorites.map((f, i) => {
                const won = !!winnerSiren && f.siren === winnerSiren;
                return (
                  <li key={f.siren || i} className={won ? 'won' : undefined}>
                    <span className="cote case-rank">{i + 1}</span>
                    <FirmName siren={f.siren} name={f.name} className="case-name" />
                    {won && <span className="chip-winner">{copy.winnerChip}</span>}
                  </li>
                );
              })}
            </ol>
          ) : (
            <p className="no-fav">{copy.tender.noFavorite}</p>
          )}
        </section>
        <section className="case-winner">
          <h3 className="cote">{copy.verification.winner}</h3>
          <p className="case-name">{c.winner ? <FirmName siren={c.winner.siren} name={c.winner.name} /> : 'Non publié'}</p>
          {c.winner?.siren && !c.winner.name.startsWith('SIREN ') && c.winner.name !== HIDDEN_NAME && (
            <p className="case-siren num">SIREN {c.winner.siren.replace(/(\d{3})(\d{3})(\d{3})/, '$1 $2 $3')}</p>
          )}
        </section>
      </div>
      <nav className="case-nav" aria-label="Autres cas">
        <button type="button" className="nav-btn" onClick={onPrev} aria-label="Cas précédent">
          ←
        </button>
        {position && <span className="num">{position}</span>}
        <button type="button" className="nav-btn" onClick={onNext} aria-label="Cas suivant">
          →
        </button>
      </nav>
    </article>
  );
}
