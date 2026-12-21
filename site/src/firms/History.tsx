import { copy } from '../lib/copy';
import { day, euros, int, NBSP, NNBSP, pct } from '../lib/format';
import type { FirmProfile } from '../lib/types';
import { FirmName } from '../components/FirmName';
import { firmDisplayName } from './FirmSearch';

export function History({ profile: p, runYear }: { profile: FirmProfile; runYear: number }) {
  const h = copy.firm.history;
  return (
    <>
      <Years years={p.years} runYear={runYear} />
      <div className="hist-cols">
        <section className="hist-col" aria-labelledby="h-trades">
          <h3 id="h-trades" className="cote hist-h">
            <span>{h.trades}</span>
            <span>{h.winsHead}</span>
          </h3>
          {p.trades.length ? (
            <ul className="hist-list">
              {p.trades.map((t) => (
                <li key={t.cpv4} className="hl-trade">
                  <span className="hl-name">{t.label || t.cpv4}</span>
                  <span className="hl-n num">{int(t.wins)}</span>
                  <span className="hl-share">
                    <span className="share-bar" aria-hidden="true">
                      <span style={{ width: `${Math.max(1, t.share * 100)}%` }} />
                    </span>
                    <span className="num">
                      {pct(t.share)}
                      {NNBSP}%
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="hist-empty">{h.empty}</p>
          )}
        </section>

        <section className="hist-col" aria-labelledby="h-buyers">
          <h3 id="h-buyers" className="cote hist-h">
            <span>{h.buyers}</span>
            <span>{h.winsHead}</span>
          </h3>
          {p.buyers.length ? (
            <ul className="hist-list">
              {p.buyers.map((b) => (
                <li key={b.siren || b.name}>
                  <span className="hl-name">{b.name || copy.firm.buyerNoName(b.siren)}</span>
                  <span className="hl-n num">{int(b.wins)}</span>
                  {b.last && <span className="hl-sub">{h.buyerLast(day(b.last))}</span>}
                </li>
              ))}
            </ul>
          ) : (
            <p className="hist-empty">{h.empty}</p>
          )}
        </section>

        <section className="hist-col" aria-labelledby="h-partners">
          <h3 id="h-partners" className="cote hist-h">
            <span>{h.partners}</span>
            {p.partners.length > 0 && <span>{h.togetherHead}</span>}
          </h3>
          {p.partners.length ? (
            <ul className="hist-list">
              {p.partners.map((g) => (
                <li key={g.siren}>
                  <FirmName siren={g.siren} name={firmDisplayName(g)} className="hl-name hl-firm" />
                  <span className="hl-n num">
                    {int(g.together)}
                    <span className="sr-only"> {h.togetherUnit(g.together)}</span>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="hist-empty">{h.noPartner}</p>
          )}
        </section>
      </div>
      {p.amount_median != null && (
        <p className="hist-median">
          {h.median}
          {NBSP}: <span className="num">{euros(p.amount_median)}</span>
        </p>
      )}
    </>
  );
}

// Wins per year: thin vertical bars on paper, the current year in pale blue.
function Years({ years, runYear }: { years: FirmProfile['years']; runYear: number }) {
  if (!years.length) return null;
  const max = Math.max(1, ...years.map((y) => y.wins));
  return (
    <section className="years" aria-labelledby="h-years">
      <h3 id="h-years" className="cote">
        {copy.firm.history.years}
      </h3>
      <div className="years-scroll">
        <ol className="years-chart">
          {years.map((y) => {
            const current = y.year === runYear;
            return (
              <li key={y.year} className={current ? 'yr is-current' : 'yr'}>
                <span className="sr-only">
                  {y.year}
                  {current ? ` (${copy.firm.history.current})` : ''}
                  {NBSP}: {int(y.wins)} {y.wins > 1 ? 'marchés' : 'marché'}
                </span>
                <span className="yr-n num" aria-hidden="true">
                  {int(y.wins)}
                </span>
                <span className="yr-track" aria-hidden="true">
                  <span className="yr-bar" style={{ height: `${(100 * y.wins) / max}%` }} />
                </span>
                <span className="cote yr-year" aria-hidden="true">
                  {y.year}
                </span>
                {current && (
                  <span className="cote yr-current" aria-hidden="true">
                    {copy.firm.history.current}
                  </span>
                )}
              </li>
            );
          })}
        </ol>
      </div>
    </section>
  );
}
