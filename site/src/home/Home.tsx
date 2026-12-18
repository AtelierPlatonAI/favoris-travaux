import { useEffect, useMemo, useRef, useState } from 'react';
import { copy } from '../lib/copy';
import { day, int, NBSP, NNBSP, pct, plural } from '../lib/format';
import { href, reducedMotion } from '../lib/router';
import type { Meta } from '../lib/types';
import { FranceMap, MAP_NAMES, RAMP, EMPTY, classLabels, makeClasses } from './FranceMap';
import { Search } from './Search';
import { DeptSection } from './DeptSection';
import { Highlight } from '../tender/Highlight';

export function Home({ meta, dept }: { meta: Meta | null; dept: string | null }) {
  const counts = useMemo(() => Object.fromEntries((meta?.departments ?? []).map((d) => [d.code, d.tenders])), [meta]);
  const bounds = useMemo(() => makeClasses(Object.values(counts)), [counts]);
  const section = useRef<HTMLDivElement>(null);

  // Clicking a department (or opening its link) brings its list into view.
  useEffect(() => {
    if (!dept || !section.current) return;
    const top = section.current.getBoundingClientRect().top;
    if (top > window.innerHeight * 0.6 || top < -10) {
      section.current.scrollIntoView({ behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start' });
    }
  }, [dept]);

  return (
    <>
      <section className="hero wrap" aria-labelledby="titre">
        <div className="hero-text">
          <h1 id="titre" className="hero-title">
            {copy.home.title}
          </h1>
          <div className="hero-intro">
            <p className="hero-sub">{meta ? copy.home.subtitle(meta.model.contracts) : NBSP}</p>
            {meta && (
              <p className="hero-figures">
                <span className="mono strong">{int(meta.open_tenders)}</span> appels d'offres ouverts,{' '}
                <span className="mono strong">{int(meta.open_lots)}</span> lots. Mis à jour le{' '}
                <time dateTime={meta.notices_date || meta.generated_at}>
                  {day(meta.notices_date || meta.generated_at)}
                </time>
                .
              </p>
            )}
          </div>
          {meta && <Honesty meta={meta} />}
          <div className="hero-search">
            <Search />
          </div>
        </div>
        <div className="hero-map">
          <FranceMap counts={counts} bounds={bounds} selected={dept} />
          <Legend bounds={bounds} />
        </div>
        <div className="hero-list">
          <DeptList meta={meta} selected={dept} />
        </div>
      </section>
      <div ref={section} className="dept-anchor" />
      {dept ? (
        <DeptSection key={dept} code={dept} meta={meta} />
      ) : (
        <section className="wrap dept-prompt">
          <p>Choisissez un département sur la carte ou dans la liste pour voir ses appels d'offres et leurs favoris.</p>
        </section>
      )}
    </>
  );
}

function Honesty({ meta }: { meta: Meta }) {
  const { top5, incumbent_top5 } = meta.model;
  return (
    <aside className="honesty panel" aria-label="Ce que ça vaut">
      <div className="panel-head small">
        <span className="tag">Ce que ça vaut</span>
        <span className="tag mono">
          {int(meta.model.test_queries)} cas de {meta.model.test_period || '2026'}
        </span>
      </div>
      <div className="honesty-body">
        <dl className="honesty-bars">
          <div>
            <dt>Nos 5 favoris</dt>
            <dd>
              <Highlight p={top5} scale={0.5} className="honesty-hl">
                <span className="honesty-n">
                  {pct(top5)}
                  {NNBSP}%
                </span>
              </Highlight>
            </dd>
          </div>
          <div>
            <dt>Qui a déjà travaillé pour l'acheteur</dt>
            <dd>
              <Highlight p={incumbent_top5} scale={0.5} className="honesty-hl muted">
                <span className="honesty-n">
                  {pct(incumbent_top5)}
                  {NNBSP}%
                </span>
              </Highlight>
            </dd>
          </div>
        </dl>
        <p>{copy.home.honesty(top5, incumbent_top5)}</p>
        <p>
          <a href={href.verification} className="arrow-link">
            {copy.home.honestyLink}
            <span aria-hidden="true"> →</span>
          </a>
        </p>
      </div>
    </aside>
  );
}

function Legend({ bounds }: { bounds: number[] }) {
  const labels = classLabels(bounds);
  return (
    <figure className="legend">
      <figcaption className="tag">{copy.home.legend}</figcaption>
      <ul>
        <li>
          <span className="sw" style={{ background: EMPTY }} />
          <span className="mono">0</span>
        </li>
        {labels.map((l, i) => (
          <li key={i}>
            <span className="sw" style={{ background: RAMP[i] }} />
            <span className="mono">{l}</span>
          </li>
        ))}
      </ul>
    </figure>
  );
}

const LIST_SHORT = 12;

function DeptList({ meta, selected }: { meta: Meta | null; selected: string | null }) {
  const [open, setOpen] = useState(false);
  if (!meta) return null;
  const all = [...meta.departments].sort((a, b) => b.tenders - a.tenders || a.code.localeCompare(b.code));
  const max = all[0]?.tenders || 1;
  const shown = open ? all : all.slice(0, LIST_SHORT);
  return (
    <nav className="dept-list" aria-label="Départements, du plus au moins d'appels d'offres">
      <p className="tag">Départements</p>
      <ol>
        {shown.map((d) => (
          <li key={d.code}>
            <a href={href.dept(d.code)} aria-current={d.code === selected ? 'page' : undefined}>
              <span className="mono dl-code">{d.code}</span>
              <span className="dl-name">{d.name || MAP_NAMES[d.code] || d.code}</span>
              <span className="dl-bar" aria-hidden="true">
                <span style={{ width: `${(100 * d.tenders) / max}%` }} />
              </span>
              <span className="mono dl-n">{int(d.tenders)}</span>
            </a>
          </li>
        ))}
      </ol>
      {all.length > LIST_SHORT && (
        <button type="button" className="text-button" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? copy.tender.fold : `Voir les ${all.length} ${plural(all.length, 'département', 'départements')}`}
        </button>
      )}
    </nav>
  );
}
