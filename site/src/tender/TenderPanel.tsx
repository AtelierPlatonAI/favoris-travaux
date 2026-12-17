import { useState } from 'react';
import { copy, reasonLines } from '../lib/copy';
import { day, isPast, isUrgent, lotNumber, NBSP, NNBSP, pct, time } from '../lib/format';
import { href } from '../lib/router';
import type { Lot, Tender } from '../lib/types';
import { Highlight } from './Highlight';

const LOTS_SHOWN = 3;

export function TenderPanel({ tender: t, full = false }: { tender: Tender; full?: boolean }) {
  const [allLots, setAllLots] = useState(full);
  const many = t.lots.length > LOTS_SHOWN && !full;
  const lots = many && !allLots ? t.lots.slice(0, LOTS_SHOWN) : t.lots;
  const urgent = isUrgent(t.deadline);
  const closed = isPast(t.deadline);
  const hour = time(t.deadline);
  const titleId = `t-${t.id}`;

  return (
    <article className={`panel tender${full ? ' full' : ''}`} aria-labelledby={titleId}>
      <header className="panel-head">
        <div className="ph-buyer">
          <span className="tag">{copy.tender.buyer}</span>
          <span className="ph-buyer-name">{t.buyer || 'Acheteur non précisé'}</span>
        </div>
        <div className="ph-deadline">
          <span className="tag">{closed ? copy.tender.closed : copy.tender.deadline}</span>
          {t.deadline ? (
            <span className={urgent ? 'ph-date urgent' : closed ? 'ph-date closed' : 'ph-date'}>
              <time dateTime={t.deadline}>{day(t.deadline)}</time>
              {hour && <span className="ph-hour">{hour}</span>}
            </span>
          ) : (
            <span className="ph-date">non précisée</span>
          )}
        </div>
      </header>

      <div className="panel-body">
        <h3 className="t-title" id={titleId}>
          {full ? t.title || "Appel d'offres sans intitulé" : <a href={href.tender(t.id)}>{t.title || "Appel d'offres sans intitulé"}</a>}
        </h3>
        <p className="t-meta">
          {t.procedure && <span>{t.procedure}</span>}
          {t.trades.length > 0 && <span>{t.trades.join(', ')}</span>}
          {t.published && (
            <span>
              {copy.tender.published} <time dateTime={t.published}>{day(t.published)}</time>
            </span>
          )}
          {t.url && (
            <span>
              <a href={t.url} target="_blank" rel="noopener noreferrer" className="arrow-link">
                {copy.tender.boamp}
                <span aria-hidden="true"> →</span>
              </a>
            </span>
          )}
        </p>
        {!t.buyer_known && <p className="t-unknown">{copy.tender.unknownBuyer}</p>}
      </div>

      <table className="lots">
        <colgroup>
          <col className="c-n" />
          <col className="c-title" />
          <col className="c-favs" />
        </colgroup>
        <thead>
          <tr>
            <th scope="col" colSpan={2}>
              {copy.tender.lot}
            </th>
            <th scope="col">{copy.tender.favorites}</th>
          </tr>
        </thead>
        <tbody>
          {lots.map((lot, i) => (
            <LotRow key={`${lot.n}-${i}`} lot={lot} single={t.lots.length === 1} open={full} />
          ))}
        </tbody>
      </table>
      {many && (
        <button type="button" className="more-lots" aria-expanded={allLots} onClick={() => setAllLots(!allLots)}>
          {allLots ? copy.tender.fold : copy.tender.moreLots(t.lots.length - LOTS_SHOWN)}
        </button>
      )}
    </article>
  );
}

function LotRow({ lot, single, open: startOpen }: { lot: Lot; single: boolean; open: boolean }) {
  const [open, setOpen] = useState(startOpen);
  const favs = lot.favorites;
  const showAll = open || favs.length === 1;
  const shown = showAll ? favs : favs.slice(0, 1);
  const label = lot.n > 0 ? `${copy.tender.lot} ${lotNumber(lot.n)}` : single ? 'Lot unique' : copy.tender.lot;

  return (
    <tr className={showAll && favs.length ? 'lot is-open' : 'lot'}>
      <th scope="row" className="lot-n">
        {label}
      </th>
      <td className="lot-title">{lot.title}</td>
      <td className="lot-favs">
        {favs.length === 0 ? (
          <p className="no-fav">{copy.tender.noFavorite}</p>
        ) : (
          <>
            <span className="tag only-mobile">{copy.tender.favorites}</span>
            <ol className="favs">
              {shown.map((f, i) => {
                const reasons = reasonLines(f.reasons);
                const ev = f.evidence[0];
                return (
                  <li key={f.siren || i} className={i === 0 ? 'fav first' : 'fav'}>
                    <div className="fav-line">
                      <Highlight p={f.p} className="fav-name">
                        {f.name}
                      </Highlight>
                      <span className="fav-p mono">
                        {pct(f.p)}
                        {NNBSP}%
                      </span>
                    </div>
                    {showAll && reasons.length > 0 && <p className="fav-why">{reasons.join(' · ')}</p>}
                    {showAll && ev && (
                      <p className="fav-ev">
                        {copy.tender.evidence(ev.title, ev.year)}
                        {ev.same_buyer && <span className="same-buyer">{copy.tender.sameBuyer}</span>}
                      </p>
                    )}
                  </li>
                );
              })}
            </ol>
            <div className="lot-foot">
              {favs.length > 1 && !startOpen && (
                <button type="button" className="text-button" aria-expanded={open} onClick={() => setOpen(!open)}>
                  {open ? copy.tender.fold : copy.tender.moreFavorites(favs.length - 1)}
                </button>
              )}
              {lot.confidence != null && lot.confidence > 0 && (
                <p className="confidence">
                  {copy.tender.confidence}
                  {NBSP}: <span className="mono">{pct(lot.confidence)}{NNBSP}%</span>
                </p>
              )}
            </div>
          </>
        )}
      </td>
    </tr>
  );
}
