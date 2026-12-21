import type { ReactNode } from 'react';
import { copy, familyLine } from '../lib/copy';
import { dayShort, isPast, isUrgent, lotNumber, NBSP, NNBSP, pct } from '../lib/format';
import { href } from '../lib/router';
import type { Driver, DriverFamily, FirmLot } from '../lib/types';
import { FirmName } from '../components/FirmName';
import { MAP_NAMES } from '../home/FranceMap';
import { Bar } from '../tender/Bar';

const ORDER: DriverFamily[] = ['text', 'buyer', 'local', 'profile'];

// "2e favori": the ordinal letter stays in lower case inside the cote.
export function RankLabel({ rank }: { rank: number }) {
  if (rank === 1) return <>{copy.firm.chances.rank(1)}</>;
  return (
    <>
      {rank}
      <span className="ord">e</span> favori
    </>
  );
}

// The drivers as one segmented bar: a segment per family, length = share, a 2 px gap between segments.
export function DriverBar({ drivers }: { drivers: Driver[] }) {
  const sum = drivers.reduce((s, d) => s + d.share, 0) || 1;
  const described = drivers.map((d) => `${copy.firm.families[d.family]} ${pct(d.share)}${NNBSP}%`).join(', ');
  return (
    <span className="drivers grow" role="img" aria-label={described}>
      {drivers.map((d) => (
        <span key={d.family} className={`drv fam-${d.family}`} style={{ flexGrow: d.share / sum }} />
      ))}
    </span>
  );
}

export function ChanceCard({ lot: l }: { lot: FirmLot }) {
  const urgent = isUrgent(l.deadline);
  const closed = isPast(l.deadline);
  const deptName = MAP_NAMES[l.dept];
  const titleId = `c-${l.tender}-${l.lot}`;

  // Reason lines follow the bar; without drivers, the fixed order. A family with nothing to say has no line.
  const families = l.drivers.length ? l.drivers.map((d) => d.family) : ORDER;
  const lines = families.map((family) => ({ family, text: familyLine(family, l.facts) })).filter((x) => x.text);
  const ev = l.evidence[0];
  const evidence: ReactNode = ev && (
    <p className="why-ev">
      <span className="voice">{copy.tender.evidence(ev.title, ev.year)}</span>
      {ev.same_buyer && <span className="same-buyer">{copy.tender.sameBuyer}</span>}
    </p>
  );
  const evOnText = lines.some((x) => x.family === 'text');

  return (
    <article className="fiche chance" aria-labelledby={titleId}>
      <div className="chance-top">
        <div className="chance-main">
          <p className="cote chance-where">
            {l.dept && <span>{deptName ? `${deptName} (${l.dept})` : l.dept}</span>}
            <span>{l.lot > 0 ? `${copy.tender.lot} ${lotNumber(l.lot)}` : copy.firm.chances.lotUnique}</span>
            {l.deadline && (
              <span>
                {closed ? copy.tender.closed : copy.tender.deadline}{' '}
                <time dateTime={l.deadline} className={urgent ? 'chance-date is-urgent' : 'chance-date'}>
                  {dayShort(l.deadline)}
                </time>
              </span>
            )}
          </p>
          <h3 className="chance-title" id={titleId}>
            <a href={href.tender(l.tender)}>{l.title || copy.tender.untitled}</a>
          </h3>
          <p className="chance-meta">
            {l.lot_title && <span>{l.lot_title}</span>}
            {l.buyer && <span>{l.buyer}</span>}
          </p>
        </div>
        <div className="chance-side">
          <p className="cote chance-rank">
            <RankLabel rank={l.rank} />
          </p>
          <p className="chance-p num">
            {pct(l.p)}
            {NNBSP}%
          </p>
          <span className="chance-bar grow">
            <Bar p={l.p} />
          </span>
        </div>
      </div>

      {(lines.length > 0 || l.drivers.length > 0 || ev || l.ahead.length > 0) && (
        <div className="chance-why">
          {(lines.length > 0 || l.drivers.length > 0) && (
            <div className="why-head">
              <p className="cote">{copy.firm.chances.why}</p>
              {l.drivers.length > 0 && <DriverBar drivers={l.drivers} />}
            </div>
          )}
          {lines.length > 0 && (
            <ul className="why-list">
              {lines.map((x) => (
                <li key={x.family} className="why">
                  <span className={`sq fam-${x.family}`} aria-hidden="true" />
                  <span className="why-fam">{copy.firm.families[x.family]}</span>
                  <span className="why-text">{x.text}</span>
                  {x.family === 'text' && evidence}
                </li>
              ))}
            </ul>
          )}
          {!evOnText && evidence && <div className="why-ev-alone">{evidence}</div>}
          {l.ahead.length > 0 && (
            <p className="chance-ahead">
              {copy.firm.chances.ahead}
              {NBSP}:{' '}
              {l.ahead.map((a, i) => (
                <span key={a.siren || i} className="ahead-one">
                  {i > 0 && <span className="sep"> · </span>}
                  <FirmName siren={a.siren} name={a.name} />, <span className="num">{pct(a.p)}</span>
                  {NNBSP}%
                </span>
              ))}
            </p>
          )}
        </div>
      )}
    </article>
  );
}
