import { useEffect, useId, useMemo, useState } from 'react';
import { copy } from '../lib/copy';
import { loadFirmIndex, useLoad } from '../lib/data';
import { deptLabel, int, sirenLabel } from '../lib/format';
import { href } from '../lib/router';
import type { FirmIndexEntry, Meta } from '../lib/types';
import { LoadError, Loading } from '../components/Status';
import { FirmName } from '../components/FirmName';
import { MAP_NAMES } from '../home/FranceMap';
import { Bar } from '../tender/Bar';
import { isActive, searchFirms, warm } from './search';

const MAX_SHOWN = 20;
const LEADERS = 12;

// The title keeps its text: "bien placée" carries the yellow underline.
function Title() {
  const t = copy.firms.title;
  return (
    <>
      {t.before}
      <span className="mark">{t.mark}</span>
      {t.after}
    </>
  );
}

export const firmDisplayName = (f: { siren: string; name: string }): string => f.name || copy.firm.noName(f.siren);

// #/entreprises: find a firm, or start from the firms ranked first today.
export function FirmSearch({ meta }: { meta: Meta | null }) {
  const index = useLoad('firms', loadFirmIndex);
  const list = index.status === 'ready' ? index.data.firms : null;
  const [q, setQ] = useState('');
  const id = useId();

  useEffect(() => {
    if (list) warm(list);
  }, [list]);

  const active = isActive(q);
  const found = useMemo(() => (list && active ? searchFirms(list, q, MAX_SHOWN) : null), [list, q, active]);

  const open = (e: React.FormEvent) => {
    e.preventDefault();
    const first = found?.hits[0];
    if (first) window.location.hash = href.firm(first.siren);
  };

  const total = meta?.model.firms || list?.length || 0;

  return (
    <>
      <section className="hero wrap firms-hero" aria-labelledby="titre">
        <div className="hero-main">
          <h1 id="titre" className="display hero-title">
            <Title />
          </h1>
        </div>
        <div className="hero-side">
          <p className="hero-sub">{total ? copy.firms.subtitle(total) : '\u00a0'}</p>
        </div>
      </section>

      <div className="wrap firms-body">
        <form className="search firm-search" role="search" onSubmit={open}>
          <label htmlFor={id} className="cote">
            {copy.searchLabel}
          </label>
          <div className="search-field">
            <svg className="search-icon" viewBox="0 0 20 20" aria-hidden="true">
              <circle cx="8.5" cy="8.5" r="5.75" fill="none" stroke="currentColor" strokeWidth="1.5" />
              <path d="M12.8 12.8 17 17" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
            </svg>
            <input
              id={id}
              type="search"
              className="search-input"
              placeholder={copy.firms.field}
              aria-describedby={`${id}-n`}
              value={q}
              onChange={(e) => setQ(e.target.value)}
              autoComplete="off"
              spellCheck={false}
              enterKeyHint="go"
            />
          </div>
          <p id={`${id}-n`} className="search-count" aria-live="polite">
            {active && found ? (found.n ? copy.firms.count(found.n) : copy.firms.none) : ''}
          </p>
          {active && index.status === 'loading' && <Loading label={copy.firms.loading} />}
          {found && found.hits.length > 0 && (
            <ul className="firm-results">
              {found.hits.map((f) => (
                <li key={f.siren}>
                  <ResultRow f={f} />
                </li>
              ))}
            </ul>
          )}
        </form>

        {index.status === 'error' && <LoadError what="firms" error={index.error} compact />}
        {index.status === 'loading' && !active && <Loading label={copy.firms.loading} />}
        {list && <Leaders list={list} />}
      </div>
    </>
  );
}

function ResultRow({ f }: { f: FirmIndexEntry }) {
  const dept = f.dept ? `${MAP_NAMES[f.dept] ?? 'Département'} (${f.dept})` : '';
  return (
    <a href={href.firm(f.siren)} className="fr-row">
      <span className="fr-name">{firmDisplayName(f)}</span>
      <span className="fr-meta">
        {dept && <span>{dept}</span>}
        <span className="num">{copy.firms.wins(f.wins)}</span>
        {f.top10 > 0 && <span className="num fr-open">{copy.firms.top10(f.top10)}</span>}
        {!f.name && <span className="num">SIREN {sirenLabel(f.siren)}</span>}
      </span>
      <span className="fr-arrow" aria-hidden="true">
        →
      </span>
    </a>
  );
}

// The firms ranked first on the most open lots today.
function Leaders({ list }: { list: FirmIndexEntry[] }) {
  const rows = useMemo(
    () =>
      list
        .filter((f) => f.top1 > 0)
        .sort((a, b) => b.top1 - a.top1 || b.wins - a.wins)
        .slice(0, LEADERS),
    [list],
  );
  if (!rows.length) return null;
  const max = rows[0].top1;
  return (
    <section className="leaders" aria-labelledby="leaders-title">
      <h2 id="leaders-title" className="cote leaders-title">
        {copy.firms.leaders}
      </h2>
      <table className="leaders-table">
        <thead>
          <tr>
            <th scope="col" className="cote">
              {copy.firms.leadersHead.rank}
            </th>
            <th scope="col" className="cote">
              {copy.firms.leadersHead.name}
            </th>
            <th scope="col" className="cote ld-dept-h">
              {copy.firms.leadersHead.dept}
            </th>
            <th scope="col" className="cote ld-n-h">
              {copy.firms.leadersHead.top1}
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((f, i) => (
            <tr key={f.siren}>
              <td className="cote ld-rank">{i + 1}</td>
              <td className="ld-name">
                <FirmName siren={f.siren} name={firmDisplayName(f)} />
                <span className="ld-dept-m">{deptLabel(f.dept, MAP_NAMES[f.dept])}</span>
              </td>
              <td className="ld-dept">{deptLabel(f.dept, MAP_NAMES[f.dept])}</td>
              <td className="ld-n">
                <span className="ld-count">
                  <span className="num">{int(f.top1)}</span>
                  <span className="ld-unit"> {copy.firms.leadersUnit(f.top1)}</span>
                </span>
                <span className="ld-bar">
                  <Bar p={f.top1} scale={max} />
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
