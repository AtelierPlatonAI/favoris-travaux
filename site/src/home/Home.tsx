import { useEffect, useMemo, useRef, useState } from 'react';
import { copy } from '../lib/copy';
import { day, int, NBSP, NNBSP, pct, plural } from '../lib/format';
import { href, reducedMotion } from '../lib/router';
import type { Meta } from '../lib/types';
import { Planche } from '../components/Planche';
import { Bar } from '../tender/Bar';
import { FranceMap, MAP_NAMES, RAMP, classLabels, makeClasses } from './FranceMap';
import { Search } from './Search';
import { DeptSection } from './DeptSection';

// The title keeps its text: only the word "favori" is cut out to carry the yellow underline.
function Title() {
  const t = copy.home.title;
  const at = t.indexOf('favori');
  if (at < 0) return <>{t}</>;
  return (
    <>
      {t.slice(0, at)}
      <span className="mark">favori</span>
      {t.slice(at + 'favori'.length)}
    </>
  );
}

export function Home({ meta, dept }: { meta: Meta | null; dept: string | null }) {
  const counts = useMemo(() => Object.fromEntries((meta?.departments ?? []).map((d) => [d.code, d.tenders])), [meta]);
  const bounds = useMemo(() => makeClasses(Object.values(counts)), [counts]);
  const section = useRef<HTMLDivElement>(null);
  const updated = meta ? meta.notices_date || meta.generated_at : '';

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
        <div className="hero-main">
          <h1 id="titre" className="display hero-title">
            <Title />
          </h1>
          {meta && (
            <p className="hero-figures">
              <span className="num">{int(meta.open_tenders)}</span> appels d'offres ouverts, <span className="num">{int(meta.open_lots)}</span>{' '}
              lots. Mis à jour le <time dateTime={updated}>{day(updated)}</time>.
            </p>
          )}
        </div>
        <div className="hero-side">
          <p className="hero-sub">{meta ? copy.home.subtitle(meta.model.contracts) : NBSP}</p>
          {meta && <Worth meta={meta} />}
        </div>
      </section>

      <div className="wrap">
        <Planche
          className="home-planche"
          cells={[
            { label: copy.planche.drawing, value: copy.planche.drawingMap, wide: true },
            { label: copy.planche.notices, value: meta ? int(meta.open_tenders) : NBSP },
            { label: copy.planche.lots, value: meta ? int(meta.open_lots) : NBSP },
            { label: copy.planche.survey, value: meta ? <time dateTime={updated}>{day(updated)}</time> : NBSP },
            { label: copy.planche.source, value: copy.planche.sourceValue },
          ]}
        >
          <div className="home-draw">
            <div className="home-map">
              <FranceMap counts={counts} bounds={bounds} selected={dept} />
              <Legend bounds={bounds} />
            </div>
            <DeptList meta={meta} selected={dept} />
          </div>
        </Planche>
        <div className="home-search">
          <Search />
        </div>
      </div>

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

// What it is worth: two figures on the same scale, as on atelier-platon.ai.
function Worth({ meta }: { meta: Meta }) {
  const { top5, incumbent_top5 } = meta.model;
  // The phrases of the verification page, on the scale of 100 %.
  const lower = (x: string) => x.charAt(0).toLowerCase() + x.slice(1);
  const rows = [
    { p: top5, label: copy.verification.bigCaption },
    { p: incumbent_top5, label: lower(copy.verification.incumbent) },
  ];
  return (
    <section className="worth" aria-label={copy.worth.label}>
      <dl>
        {rows.map((r) => (
          <div key={r.label} className="worth-row">
            <dt className="worth-n num">
              {pct(r.p)}
              {NNBSP}%
            </dt>
            <dd className="worth-label">{r.label}</dd>
            <dd className="worth-bar">
              <Bar p={r.p} scale={1} large />
            </dd>
          </div>
        ))}
      </dl>
      <p className="worth-note">{copy.verification.subtitle(meta.model.test_queries)}</p>
      <p>
        <a href={href.verification} className="link-arrow">
          {copy.home.honestyLink}
        </a>
      </p>
    </section>
  );
}

export function Legend({
  bounds,
  label = copy.home.legend,
  items,
}: {
  bounds: number[];
  label?: string;
  // Explicit classes (firm pages with few departments): only the classes in use.
  items?: { label: string; k: number }[];
}) {
  const labels = classLabels(bounds);
  const shown = items ?? labels.map((l, k) => ({ label: l, k }));
  return (
    <div className="legend">
      <p className="cote">{label}</p>
      <ul>
        <li>
          <span className="sw sw-zero" />
          <span className="cote">{copy.planche.none}</span>
        </li>
        {shown.map((c) => (
          <li key={c.k}>
            <span className="sw" style={{ background: RAMP[c.k] }} />
            <span className="cote">{c.label}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

const LIST_SHORT = 15;

// The nomenclature of the drawing: the departments, sorted by number of tenders.
function DeptList({ meta, selected }: { meta: Meta | null; selected: string | null }) {
  const [open, setOpen] = useState(false);
  if (!meta) return <div className="nomenclature" />;
  const all = [...meta.departments].sort((a, b) => b.tenders - a.tenders || a.code.localeCompare(b.code));
  const max = all[0]?.tenders || 1;
  const shown = open ? all : all.slice(0, LIST_SHORT);
  return (
    <nav className={open ? 'nomenclature is-open' : 'nomenclature'} aria-label="Départements, du plus au moins d'appels d'offres">
      <div className="nomenclature-head">
        <p className="cote">{copy.planche.nomenclature}</p>
        <p className="cote nomenclature-sort">{copy.planche.sortedBy}</p>
      </div>
      <ol>
        {shown.map((d) => (
          <li key={d.code}>
            <a href={href.dept(d.code)} aria-current={d.code === selected ? 'page' : undefined}>
              <span className="dl-code num">{d.code}</span>
              <span className="dl-name">{d.name || MAP_NAMES[d.code] || d.code}</span>
              <span className="dl-bar" aria-hidden="true">
                <span style={{ width: `${(100 * d.tenders) / max}%` }} />
              </span>
              <span className="dl-n num">{int(d.tenders)}</span>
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
