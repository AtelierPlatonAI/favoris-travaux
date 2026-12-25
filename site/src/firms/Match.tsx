import type { ReactNode } from 'react';
import { copy } from '../lib/copy';
import { dayShort, deptLabel, isPast, isUrgent, lotNumber, NBSP, NNBSP, pct } from '../lib/format';
import { href } from '../lib/router';
import type { MatchLot } from '../lib/types';
import { MAP_NAMES } from '../home/FranceMap';
import { Bar } from '../tender/Bar';

// The pipeline cuts the title of a won contract at 160 characters, sometimes in the middle of a word.
const CUT_AT = 160;
const wonTitle = (title: string): string =>
  title.length < CUT_AT ? title : `${title.replace(/\s+\S*$/, '').replace(/[\s,;:(/-]+$/, '')}…`;

// An open lot of the firm's trade: how much it looks like the contracts the firm wins, then the plain facts.
export function MatchCard({ lot: l }: { lot: MatchLot }) {
  const t = copy.firm.match;
  const urgent = isUrgent(l.deadline);
  const closed = isPast(l.deadline);
  const titleId = `m-${l.tender}-${l.lot}`;
  // One chance in N: at least one bid, the firm's own.
  const n = l.bids == null ? null : Math.max(1, Math.round(l.bids));
  const area = l.dept ? t.area(l.dept_wins, deptLabel(l.near_dept, MAP_NAMES[l.near_dept])) : '';

  return (
    <article className="fiche match" aria-labelledby={titleId}>
      <div className="match-top">
        <div className="match-main">
          <p className="cote match-where">
            {l.dept && <span>{deptLabel(l.dept, MAP_NAMES[l.dept])}</span>}
            <span>{l.lot > 0 ? `${copy.tender.lot} ${lotNumber(l.lot)}` : t.lotUnique}</span>
            {l.deadline && (
              <span>
                {closed ? copy.tender.closed : copy.tender.deadline}{' '}
                <time dateTime={l.deadline} className={urgent ? 'match-date is-urgent' : 'match-date'}>
                  {dayShort(l.deadline)}
                </time>
              </span>
            )}
          </p>
          <h3 className="match-title" id={titleId}>
            <a href={href.tender(l.tender)}>{l.title || copy.tender.untitled}</a>
          </h3>
          <p className="match-meta">
            {l.lot_title && <span>{l.lot_title}</span>}
            {l.buyer && <span>{l.buyer}</span>}
          </p>
        </div>
        <div className="match-side">
          <p className="cote match-label">{t.trade}</p>
          <p className="match-pct num">
            {pct(l.trade)}
            {NNBSP}%
          </p>
          <span className="match-bar grow">
            <Bar p={l.trade} scale={1} />
          </span>
        </div>
      </div>

      <dl className="marks">
        {n != null && (
          <Mark label={t.ifBids} strong>
            <span className="mark-odds num">{t.odds(n)}</span>
            {n > 1 && <span className="mark-bids num">{t.bids(n)}</span>}
          </Mark>
        )}
        {area && <Mark label={t.areaLabel}>{area}</Mark>}
        {l.buyer_wins > 0 && <Mark label={t.buyerLabel}>{t.buyer(l.buyer_wins, l.buyer_last_year)}</Mark>}
        {l.closest && (
          <Mark label={t.wonLabel}>
            <span className="voice">
              «{NBSP}
              {wonTitle(l.closest.title)}
              {NBSP}»
            </span>
            {l.closest.year ? `${NBSP}(${l.closest.year})` : ''}
          </Mark>
        )}
      </dl>
    </article>
  );
}

function Mark({ label, strong = false, children }: { label: string; strong?: boolean; children: ReactNode }) {
  return (
    <div className={strong ? 'mark-row is-strong' : 'mark-row'}>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}
