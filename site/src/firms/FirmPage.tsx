import { useEffect, useMemo, useState } from 'react';
import { copy, SITE_NAME } from '../lib/copy';
import { loadFirm, NotFoundError, useLoad } from '../lib/data';
import { day, deptLabel, int, isPast, NBSP, plural } from '../lib/format';
import { href } from '../lib/router';
import type { FirmFile, Meta } from '../lib/types';
import { Planche } from '../components/Planche';
import { LoadError, Loading } from '../components/Status';
import { ATELIER_URL } from '../components/Header';
import { FranceMap, MAP_NAMES, makeClasses } from '../home/FranceMap';
import { Legend } from '../home/Home';
import { ChanceCard } from './Chance';
import { Competitors } from './Competitors';
import { History } from './History';

const CHANCES_SHOWN = 5;
const NOMENCLATURE_SHORT = 10;

const titleOf = (f: FirmFile): string => (f.hidden ? copy.firm.hiddenTitle : f.name || copy.firm.noName(f.siren));

// #/entreprise/<siren>: where this firm is well placed today, against whom, and what it has won.
export function FirmPage({ siren, meta }: { siren: string; meta: Meta | null }) {
  const file = useLoad(`firm/${siren}`, () => loadFirm(siren));

  useEffect(() => {
    if (file.status === 'ready') document.title = `${titleOf(file.data)} | ${SITE_NAME}`;
    else if (file.status === 'error' && file.error instanceof NotFoundError) document.title = `${copy.firm.unknownTitle} | ${SITE_NAME}`;
  }, [file]);

  if (file.status === 'loading')
    return (
      <section className="wrap firm-page">
        <Loading label={copy.firm.loading} />
      </section>
    );
  if (file.status === 'error') {
    if (file.error instanceof NotFoundError) return <Unknown siren={siren} />;
    return <LoadError what="firm" error={file.error} />;
  }
  return <Firm f={file.data} meta={meta} />;
}

function Unknown({ siren }: { siren: string }) {
  return (
    <section className="wrap notice-page firm-unknown">
      <p className="cote">
        {copy.firm.label}
        {/^\d{9}$/.test(siren) ? ` · ${copy.firm.siren(siren)}` : ''}
      </p>
      <h1 className="display">{copy.firm.unknownTitle}</h1>
      <div className="note">
        <p>{copy.firm.unknown}</p>
        <p>
          <a href={href.firms} className="link-arrow">
            {copy.firm.unknownLink}
          </a>
        </p>
      </div>
    </section>
  );
}

function Firm({ f, meta }: { f: FirmFile; meta: Meta | null }) {
  const p = f.profile;
  const main = p.main_dept;
  const runYear = Number((f.generated_at || meta?.generated_at || new Date().toISOString()).slice(0, 4));
  const open = copy.firm.ledeOpen(f.open.top10);

  return (
    <article className="firm-page" aria-labelledby="titre">
      <header className="wrap firm-hero">
        <p className="cote firm-label">
          <span>{copy.firm.label}</span>
          <span>{copy.firm.siren(f.siren)}</span>
          {main && p.depts.length > 0 && <span>{deptLabel(main, MAP_NAMES[main])}</span>}
        </p>
        <h1 id="titre" className={f.hidden ? 'firm-title is-hidden' : 'firm-title'}>
          {titleOf(f)}
        </h1>
        <p className="lede firm-lede">
          {copy.firm.lede(p.wins, p.wins_24m)}{' '}
          {f.open.top10 > 0 ? (
            <>
              {open.before}
              <span className="mark">{open.mark}</span>
              {open.after}
            </>
          ) : (
            copy.firm.ledeNone
          )}
        </p>
        {f.hidden && <p className="firm-hidden-note">{copy.firm.hiddenText}</p>}
      </header>

      <div className="wrap">
        <Footprint f={f} />
      </div>

      <section className="wrap firm-section" aria-labelledby="s-chances">
        <div className="firm-section-head">
          <h2 id="s-chances" className="title">
            {copy.firm.chances.title}
          </h2>
          {f.open.lots.length > 0 && (
            <p className="firm-section-sub">{copy.firm.chances.subtitle(f.open.lots.length, f.open.candidate)}</p>
          )}
        </div>
        <Chances f={f} />
      </section>

      <section className="wrap firm-section" aria-labelledby="s-rivals">
        <div className="firm-section-head">
          <h2 id="s-rivals" className="title">
            {copy.firm.competitors.title}
          </h2>
          {f.competitors.length > 0 && <p className="firm-section-sub">{copy.firm.competitors.subtitle}</p>}
        </div>
        <Competitors list={f.competitors} />
      </section>

      <section className="wrap firm-section" aria-labelledby="s-history">
        <div className="firm-section-head">
          <h2 id="s-history" className="title">
            {copy.firm.history.title}
          </h2>
        </div>
        <History profile={p} runYear={runYear} />
      </section>

      <div className="wrap">
        <aside className="firm-end" aria-label={copy.firm.end.title}>
          <div>
            <p className="firm-end-know">
              <strong>{copy.firm.end.title}</strong>
              {NBSP}: {copy.firm.end.text}
            </p>
            <p className="firm-end-call">{copy.firm.end.call}</p>
          </div>
          <a href={ATELIER_URL} className="btn" rel="noopener">
            {copy.nav.atelier}
            <span aria-hidden="true">→</span>
          </a>
        </aside>
      </div>
    </article>
  );
}

function Chances({ f }: { f: FirmFile }) {
  const [all, setAll] = useState(false);
  const lots = f.open.lots;
  if (!lots.length)
    return (
      <p className="firm-empty">
        {f.open.candidate > 0 ? copy.firm.chances.emptyCandidate(f.open.candidate) : copy.firm.chances.empty}
      </p>
    );
  // Lots closed since the last run go last, each group in its original order.
  const now = Date.now();
  const ordered = [...lots.filter((l) => !isPast(l.deadline, now)), ...lots.filter((l) => isPast(l.deadline, now))];
  const shown = all ? ordered : ordered.slice(0, CHANCES_SHOWN);
  const rest = lots.length - CHANCES_SHOWN;
  return (
    <>
      <ol className="chances">
        {shown.map((l) => (
          <li key={`${l.tender}-${l.lot}`}>
            <ChanceCard lot={l} />
          </li>
        ))}
      </ol>
      {rest > 0 && (
        <button type="button" className="text-button chances-more" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? copy.firm.chances.fold : copy.firm.chances.more(rest)}
        </button>
      )}
    </>
  );
}

// Classes of the footprint. With fewer than 5 distinct counts, each count gets its own class, at the light end of
// the ramp, so that the main department is always the lightest; otherwise the classes of the home map.
function firmClasses(values: number[]): { bounds: number[]; items?: { label: string; k: number }[] } {
  const distinct = [...new Set(values.filter((v) => v > 0))].sort((a, b) => a - b);
  if (distinct.length >= 5 || !distinct.length) return { bounds: makeClasses(values) };
  const k = distinct.length;
  const bounds = [...Array(5 - k).fill(1), ...distinct.slice(1)];
  return { bounds, items: distinct.map((v, i) => ({ label: int(v), k: 5 - k + i })) };
}

// The drawing of the page: the firm's wins on the map of France, with its nomenclature and title block.
function Footprint({ f }: { f: FirmFile }) {
  const p = f.profile;
  const t = copy.firm.planche;
  const counts = useMemo(() => Object.fromEntries(p.depts.map((d) => [d.code, d.wins])), [p.depts]);
  const { bounds, items } = useMemo(() => firmClasses(Object.values(counts)), [counts]);
  const [lit, setLit] = useState<string | null>(null);
  const [openList, setOpenList] = useState(false);
  const depts = p.depts;
  // Wins without any department in the data: the sheet says so instead of "Aucun marché gagné".
  const deptUnknown = depts.length === 0 && p.wins > 0;
  const max = depts[0]?.wins || 1;
  const shown = openList ? depts : depts.slice(0, NOMENCLATURE_SHORT);
  const firstYear = p.first ? p.first.slice(0, 4) : '';

  return (
    <Planche
      className="home-planche firm-planche"
      label={t.legend}
      cells={[
        { label: t.drawing, value: t.legend, wide: true },
        { label: t.wins, value: int(p.wins) },
        { label: t.depts, value: deptUnknown ? NBSP : int(depts.length) },
        { label: t.first, value: firstYear || NBSP },
        { label: t.last, value: p.last ? <time dateTime={p.last}>{day(p.last)}</time> : NBSP },
        { label: t.source, value: t.sourceValue },
      ]}
    >
      <div className="home-draw">
        <div className="home-map">
          <FranceMap counts={counts} bounds={bounds} selected={null} linked={false} describe={deptUnknown ? () => t.deptUnknown : t.tip} lit={lit} />
          {depts.length > 0 && <Legend bounds={bounds} label={t.legend} items={items} />}
        </div>
        <div className={openList ? 'nomenclature firm-nomenclature is-open' : 'nomenclature firm-nomenclature'}>
          <div className="nomenclature-head">
            <h2 className="cote">{copy.planche.nomenclature}</h2>
            <p className="cote nomenclature-sort">{t.sortedBy}</p>
          </div>
          {depts.length ? (
            <ol aria-label={t.legend}>
              {shown.map((d) => (
                <li key={d.code} className="nm-row" onMouseEnter={() => setLit(d.code)} onMouseLeave={() => setLit(null)}>
                  <span className="dl-code num">{d.code}</span>
                  <span className="dl-name">{MAP_NAMES[d.code] ?? d.code}</span>
                  <span className="dl-bar" aria-hidden="true">
                    <span style={{ width: `${(100 * d.wins) / max}%` }} />
                  </span>
                  <span className="dl-n num">
                    {int(d.wins)}
                    <span className="sr-only"> {plural(d.wins, 'marché', 'marchés')}</span>
                  </span>
                </li>
              ))}
            </ol>
          ) : (
            <p className="nm-empty">{deptUnknown ? t.deptUnknown : t.tip(0)}</p>
          )}
          {depts.length > NOMENCLATURE_SHORT && (
            <button type="button" className="text-button" aria-expanded={openList} onClick={() => setOpenList(!openList)}>
              {openList ? copy.tender.fold : t.more(depts.length - NOMENCLATURE_SHORT)}
            </button>
          )}
        </div>
      </div>
    </Planche>
  );
}

