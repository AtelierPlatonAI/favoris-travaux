import { copy, sharedBuyersLine } from '../lib/copy';
import { NBSP, NNBSP, pct } from '../lib/format';
import type { Competitor } from '../lib/types';
import { FirmName } from '../components/FirmName';
import { MAP_NAMES } from '../home/FranceMap';
import { Bar } from '../tender/Bar';
import { firmDisplayName } from './FirmSearch';

const buyerName = (b: { siren: string; name: string }) => b.name || copy.firm.buyerNoName(b.siren);

export function Competitors({ list }: { list: Competitor[] }) {
  if (!list.length) return <p className="firm-empty">{copy.firm.competitors.empty}</p>;
  // The strongest competitor of the page is the full bar.
  const scale = Math.max(...list.map((c) => c.strength)) || 1;
  return (
    <ol className="rivals">
      {list.map((c, i) => (
        <li key={c.siren}>
          <RivalCard c={c} i={i + 1} scale={scale} />
        </li>
      ))}
    </ol>
  );
}

function RivalCard({ c, i, scale }: { c: Competitor; i: number; scale: number }) {
  const lines: string[] = [];
  const buyers = sharedBuyersLine(c.shared_buyers, c.buyers.map(buyerName));
  if (buyers) lines.push(buyers);
  const m = c.markets[0];
  if (m && m.label && m.dept) lines.push(copy.firm.competitors.market(m.label, MAP_NAMES[m.dept] ?? m.dept, m.dept));
  if (c.ahead_open > 0) lines.push(copy.firm.competitors.aheadOpen(c.ahead_open));

  return (
    <article className="fiche rival">
      <div className="rival-head">
        <div className="rival-who">
          <p className="cote">{copy.firm.competitors.card(i)}</p>
          <h3 className="rival-name">
            <FirmName siren={c.siren} name={firmDisplayName(c)} />
          </h3>
        </div>
        <div className="rival-strength">
          <p className="cote">{copy.firm.competitors.strength}</p>
          <p className="rival-pct num">
            {pct(c.strength)}
            {NNBSP}%
          </p>
        </div>
      </div>
      <Bar p={c.strength} scale={scale} />
      {lines.length > 0 && (
        <ul className="rival-lines">
          {lines.map((t) => (
            <li key={t}>{t}</li>
          ))}
        </ul>
      )}
      {c.example && (
        <p className="rival-ev">
          {copy.firm.competitors.example}
          {NBSP}:{' '}
          <span className="voice">
            «{NBSP}
            {c.example.title}
            {NBSP}»
          </span>
          {c.example.year ? ` (${c.example.year})` : ''}
        </p>
      )}
    </article>
  );
}
