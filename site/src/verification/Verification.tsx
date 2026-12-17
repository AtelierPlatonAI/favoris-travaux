import { useEffect, useMemo, useRef, useState } from 'react';
import { copy } from '../lib/copy';
import { loadScoreboard, useLoad } from '../lib/data';
import { day, int, NNBSP, pct } from '../lib/format';
import { reducedMotion } from '../lib/router';
import type { ScoreCase, Scoreboard } from '../lib/types';
import { LoadError, Loading } from '../components/Status';
import { Tiling, statusOf, type Status } from './Tiling';
import { CasePanel } from './CasePanel';

type Filter = 'all' | 'found' | 'missed';

export function Verification() {
  const board = useLoad('scoreboard', loadScoreboard);
  return (
    <section className="wrap verif" aria-labelledby="verif-titre">
      <header className="verif-head">
        <h1 id="verif-titre" className="page-title">
          {copy.verification.title}
        </h1>
        {board.status === 'ready' && <p className="page-sub">{copy.verification.subtitle(board.data.summary.n)}</p>}
      </header>
      {board.status === 'error' ? (
        <LoadError what="scoreboard" error={board.error} compact />
      ) : board.status === 'loading' ? (
        <Loading label="Chargement des cas de vérification." />
      ) : (
        <Board board={board.data} />
      )}
    </section>
  );
}

function useCountUp(target: number, run: boolean): number {
  const [v, setV] = useState(run ? 0 : target);
  useEffect(() => {
    if (!run) {
      setV(target);
      return;
    }
    let raf = 0;
    const t0 = performance.now();
    const dur = 900;
    const tick = (t: number) => {
      const k = Math.min(1, (t - t0) / dur);
      setV(Math.round(target * (1 - Math.pow(1 - k, 3))));
      if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, run]);
  return v;
}

function Board({ board }: { board: Scoreboard }) {
  const [animate] = useState(() => !reducedMotion());
  const { summary } = board;
  // Chronological order, oldest award first.
  const cases = useMemo(() => [...board.cases].sort((a, b) => a.awarded.localeCompare(b.awarded)), [board]);
  const counts = useMemo(() => {
    const c: Record<Status, number> = { found: 0, missed: 0, absent: 0 };
    for (const x of cases) c[statusOf(x)]++;
    return c;
  }, [cases]);
  const [filter, setFilter] = useState<Filter>('all');
  const shown = useMemo(
    () => (filter === 'all' ? cases : cases.filter((c) => (filter === 'found' ? statusOf(c) === 'found' : statusOf(c) !== 'found'))),
    [cases, filter],
  );
  const [selected, setSelected] = useState<ScoreCase | null>(() => cases.at(-1) ?? null);
  const panelRef = useRef<HTMLDivElement>(null);
  const big = useCountUp(Math.round(summary.top5 * 100), animate);

  const open = (c: ScoreCase, fromPointer: boolean) => {
    setSelected(c);
    // On narrow screens the case opens under the tiling: bring it into view.
    if (fromPointer && window.matchMedia('(max-width: 899px)').matches) {
      requestAnimationFrame(() => panelRef.current?.scrollIntoView({ behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start' }));
    }
  };
  const pos = selected ? shown.indexOf(selected) : -1;
  const step = (d: number) => {
    if (!shown.length) return;
    const i = pos < 0 ? 0 : (pos + d + shown.length) % shown.length;
    setSelected(shown[i]);
  };

  const first = cases[0]?.awarded;
  const last = cases.at(-1)?.awarded;

  return (
    <>
      <div className="figures">
        <div className="fig-big">
          <p className="big-number" aria-label={`${pct(summary.top5)} %`}>
            <span>{big}</span>
            <span className="big-pct">{NNBSP}%</span>
          </p>
          <p className="big-caption">{copy.verification.bigCaption}</p>
        </div>
        <dl className="fig-side">
          <div>
            <dt>{copy.verification.top1}</dt>
            <dd className="mono">{pct(summary.top1)}{NNBSP}%</dd>
          </div>
          <div>
            <dt>{copy.verification.top10}</dt>
            <dd className="mono">{pct(summary.top10)}{NNBSP}%</dd>
          </div>
          <div className="fig-ref">
            <dt>{copy.verification.incumbent}</dt>
            <dd className="mono">{pct(summary.incumbent_top5)}{NNBSP}%</dd>
          </div>
        </dl>
      </div>

      <div className="board">
        <div className="board-main">
          <div className="board-bar">
            <div className="filters" role="group" aria-label="Filtrer les cas">
              {(['all', 'found', 'missed'] as Filter[]).map((f) => (
                <button key={f} type="button" className="seg" aria-pressed={filter === f} onClick={() => setFilter(f)}>
                  {copy.verification.filters[f]}
                  <span className="mono seg-n">
                    {int(f === 'all' ? cases.length : f === 'found' ? counts.found : counts.missed + counts.absent)}
                  </span>
                </button>
              ))}
            </div>
          </div>
          <p className="board-legend">{copy.verification.legend}</p>
          <ul className="keys">
            <li>
              <span className="key key-found" /> Trouvé, dans les 5 favoris <span className="mono">{int(counts.found)}</span>
            </li>
            <li>
              <span className="key key-missed" /> Gagnant hors des 5 favoris <span className="mono">{int(counts.missed)}</span>
            </li>
            <li>
              <span className="key key-absent" /> {copy.verification.absent} <span className="mono">{int(counts.absent)}</span>
            </li>
          </ul>
          <Tiling cases={shown} selected={selected} onOpen={open} animate={animate} />
          {first && last && (
            <p className="board-range mono">
              <span>Attribués du {day(first)}</span>
              <span>au {day(last)}</span>
            </p>
          )}
        </div>
        <div className="board-side" ref={panelRef}>
          {selected ? (
            <CasePanel
              c={selected}
              onPrev={() => step(-1)}
              onNext={() => step(1)}
              position={pos >= 0 ? `${int(pos + 1)} sur ${int(shown.length)}` : null}
            />
          ) : (
            <p className="empty">{copy.verification.legend}</p>
          )}
        </div>
      </div>
    </>
  );
}
