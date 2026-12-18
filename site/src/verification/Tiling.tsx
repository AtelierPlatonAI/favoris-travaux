import { memo, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import type { ScoreCase } from '../lib/types';
import { day } from '../lib/format';
import { copy } from '../lib/copy';

export type Status = 'found' | 'missed' | 'absent';
export const statusOf = (c: ScoreCase): Status => (c.rank == null ? 'absent' : c.rank <= 5 ? 'found' : 'missed');

export function statusText(c: ScoreCase): string {
  if (c.rank == null) return copy.verification.absent;
  return c.rank <= 5 ? copy.verification.found(c.rank) : copy.verification.missed(c.rank);
}

interface Props {
  cases: ScoreCase[];
  selected: ScoreCase | null;
  onOpen: (c: ScoreCase, fromPointer: boolean) => void;
  animate: boolean;
}

function geometry(width: number) {
  const size = width >= 640 ? 11 : 8;
  const gap = width >= 640 ? 3 : 2;
  const pitch = size + gap;
  const cols = Math.max(10, Math.floor((width + gap) / pitch));
  return { size, gap, pitch, cols };
}

// The squares never change on hover or selection: memoised so that 2,129 rects render once.
const Squares = memo(function Squares({ cases, cols, pitch, size, wave }: { cases: ScoreCase[]; cols: number; pitch: number; size: number; wave: boolean }) {
  const rows = Math.ceil(cases.length / cols);
  const span = cols + rows;
  return (
    <g className={wave ? 'squares wave' : 'squares'}>
      {cases.map((c, i) => {
        const col = i % cols;
        const row = Math.floor(i / cols);
        const s = statusOf(c);
        const inset = s === 'absent' ? 0.5 : 0;
        return (
          <rect
            key={c.id + i}
            x={col * pitch + inset}
            y={row * pitch + inset}
            width={size - 2 * inset}
            height={size - 2 * inset}
            className={`sq sq-${s}`}
            style={wave ? { animationDelay: `${Math.round(((col + row) / span) * 650)}ms` } : undefined}
          />
        );
      })}
    </g>
  );
});

export function Tiling({ cases, selected, onOpen, animate }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [hover, setHover] = useState<number | null>(null);
  const [active, setActive] = useState(0);
  const [focused, setFocused] = useState(false);
  const [wave, setWave] = useState(animate);

  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    const inner = () => {
      const cs = getComputedStyle(el);
      return el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - 4;
    };
    setWidth(inner());
    const ro = new ResizeObserver(() => setWidth(inner()));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    if (!wave) return;
    const t = setTimeout(() => setWave(false), 1400);
    return () => clearTimeout(t);
  }, [wave]);

  const g = useMemo(() => geometry(width || 600), [width]);
  const rows = Math.ceil(cases.length / g.cols);
  const w = g.cols * g.pitch - g.gap;
  const h = Math.max(rows * g.pitch - g.gap, g.size);
  const selIndex = selected ? cases.indexOf(selected) : -1;

  useEffect(() => {
    if (selIndex >= 0) setActive(selIndex);
  }, [selIndex]);
  useEffect(() => {
    if (active >= cases.length) setActive(Math.max(0, cases.length - 1));
  }, [cases.length, active]);

  const indexAt = (e: React.MouseEvent<SVGSVGElement>) => {
    // The svg is drawn at 1:1 with a 2px margin for the selection outline.
    const r = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - r.left - 2;
    const y = e.clientY - r.top - 2;
    const col = Math.min(g.cols - 1, Math.max(0, Math.floor((x + g.gap / 2) / g.pitch)));
    const row = Math.max(0, Math.floor((y + g.gap / 2) / g.pitch));
    const i = row * g.cols + col;
    return i < cases.length ? i : null;
  };

  const onKey = (e: React.KeyboardEvent) => {
    const moves: Record<string, number> = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: g.cols, ArrowUp: -g.cols };
    if (e.key in moves) {
      e.preventDefault();
      setActive((a) => Math.min(cases.length - 1, Math.max(0, a + moves[e.key])));
    } else if (e.key === 'Home') {
      e.preventDefault();
      setActive(0);
    } else if (e.key === 'End') {
      e.preventDefault();
      setActive(cases.length - 1);
    } else if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      if (cases[active]) onOpen(cases[active], false);
    }
  };

  const mark = (i: number, cls: string) => {
    if (i < 0 || i >= cases.length) return null;
    const col = i % g.cols;
    const row = Math.floor(i / g.cols);
    return <rect key={cls} x={col * g.pitch - 1.5} y={row * g.pitch - 1.5} width={g.size + 3} height={g.size + 3} className={cls} />;
  };

  const hc = hover != null ? cases[hover] : null;
  const ac = cases[active];

  return (
    <div className="tiling" ref={box}>
      <div
        className="tiling-focus"
        tabIndex={0}
        role="application"
        aria-roledescription="pavage"
        aria-label={`${cases.length} cas. Flèches pour passer d'un cas à l'autre, Entrée pour ouvrir.`}
        onKeyDown={onKey}
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
      >
        {width > 0 && (
          <svg
            viewBox={`-2 -2 ${w + 4} ${h + 4}`}
            style={{ width: w + 4, height: h + 4 }}
            onMouseMove={(e) => setHover(indexAt(e))}
            onMouseLeave={() => setHover(null)}
            onClick={(e) => {
              const i = indexAt(e);
              if (i != null) {
                setActive(i);
                onOpen(cases[i], true);
              }
            }}
          >
            <Squares cases={cases} cols={g.cols} pitch={g.pitch} size={g.size} wave={wave} />
            {mark(selIndex, 'sq-selected')}
            {hover != null && hover !== selIndex && mark(hover, 'sq-hover')}
            {focused && mark(active, 'sq-active')}
          </svg>
        )}
      </div>
      <p className="sr-only" aria-live="polite">
        {focused && ac ? `${day(ac.awarded)}, ${ac.buyer}. ${statusText(ac)}.` : ''}
      </p>
      {hc && hover != null && (
        <div
          className="tile-tip"
          style={{
            left: Math.min((hover % g.cols) * g.pitch, Math.max(0, w - 260)),
            top: Math.floor(hover / g.cols) * g.pitch + g.pitch + 6,
          }}
          role="presentation"
        >
          <span className="num">{day(hc.awarded)}</span>
          <strong>{hc.buyer}</strong>
          <span>{statusText(hc)}</span>
        </div>
      )}
      {cases.length === 0 && <p className="tiling-empty">Aucun cas pour ce filtre.</p>}
    </div>
  );
}
