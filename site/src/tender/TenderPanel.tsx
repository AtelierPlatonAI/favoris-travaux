import { useState } from 'react';
import { copy, reasonLines } from '../lib/copy';
import { day, isPast, isUrgent, lotNumber, NBSP, NNBSP, pct, time } from '../lib/format';
import { href } from '../lib/router';
import type { Lot, Tender } from '../lib/types';
import { Bar } from './Bar';
import { FirmName } from '../components/FirmName';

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
    <article className={`fiche tender${full ? ' full' : ''}`} aria-labelledby={titleId}>
      <header className="fiche-head">
        <div className="fh-buyer">
          <span className="cote">{copy.tender.buyer}</span>
          <span className="fh-name">{t.buyer || 'Acheteur non précisé'}</span>
        </div>
        <div className="fh-date-cell">
          <span className="cote">{closed ? copy.tender.closed : copy.tender.deadline}</span>
          {t.deadline ? (
            <span className={urgent ? 'fh-date is-urgent' : closed ? 'fh-date is-closed' : 'fh-date'}>
              <time dateTime={t.deadline}>{day(t.deadline)}</time>
              {hour && <span className="fh-hour">, {hour}</span>}
            </span>
          ) : (
            <span className="fh-date">non précisée</span>
          )}
        </div>
      </header>

      <div className="fiche-body">
        <h3 className="t-title" id={titleId}>
          {full ? t.title || copy.tender.untitled : <a href={href.tender(t.id)}>{t.title || copy.tender.untitled}</a>}
        </h3>
        <p className="t-meta">
          {t.procedure && <span>{t.procedure}</span>}
          {t.trades.length > 0 && <span>{t.trades.join(', ')}</span>}
          {t.published && (
            <span>
              {copy.tender.published} <time dateTime={t.published}>{day(t.published)}</time>
            </span>
          )}
        </p>
        {t.url && (
          <p className="t-link">
            <a href={t.url} target="_blank" rel="noopener noreferrer" className="link-arrow">
              {copy.tender.boamp}
            </a>
          </p>
        )}
        {!t.buyer_known && <p className="t-unknown">{copy.tender.unknownBuyer}</p>}
      </div>

      <table className="lots">
        <colgroup>
          <col className="c-lot" />
          <col className="c-favs" />
        </colgroup>
        <thead>
          <tr>
            <th scope="col" className="cote">
              {copy.tender.lot}
            </th>
            <th scope="col" className="cote">
              {copy.tender.favorites}
            </th>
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
          <span>{allLots ? copy.tender.fold : copy.tender.moreLots(t.lots.length - LOTS_SHOWN)}</span>
          <span aria-hidden="true" className="more-lots-sign">
            {allLots ? '↑' : '↓'}
          </span>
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
      <th scope="row" className="lot-head">
        <span className="cote lot-n">{label}</span>
        {lot.title && <span className="lot-title">{lot.title}</span>}
      </th>
      <td className="lot-favs">
        {favs.length === 0 ? (
          <p className="no-fav">{copy.tender.noFavorite}</p>
        ) : (
          <>
            <span className="cote only-mobile">{copy.tender.favorites}</span>
            <ol className="favs">
              {shown.map((f, i) => {
                const reasons = reasonLines(f.reasons);
                const ev = f.evidence[0];
                return (
                  <li key={f.siren || i} className="fav">
                    <span className="cote fav-rank">{i + 1}</span>
                    <FirmName siren={f.siren} name={f.name} className="fav-name" />
                    <span className="fav-p num">
                      {pct(f.p)}
                      {NNBSP}%
                    </span>
                    <span className="fav-bar">
                      <Bar p={f.p} />
                    </span>
                    {showAll && (reasons.length > 0 || ev) && (
                      <div className="fav-more">
                        {reasons.length > 0 && <p className="fav-why">{reasons.join(' · ')}</p>}
                        {ev && (
                          <p className="fav-ev">
                            <span className="voice">{copy.tender.evidence(ev.title, ev.year)}</span>
                            {ev.same_buyer && <span className="same-buyer">{copy.tender.sameBuyer}</span>}
                          </p>
                        )}
                      </div>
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
                  {NBSP}:{' '}
                  <span className="num">
                    {pct(lot.confidence)}
                    {NNBSP}%
                  </span>
                </p>
              )}
            </div>
          </>
        )}
      </td>
    </tr>
  );
}
