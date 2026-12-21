import { useMemo, useRef, useState } from 'react';
import france from '../map/france.json';
import { href } from '../lib/router';
import { int, plural } from '../lib/format';
import { copy } from '../lib/copy';

interface Shape {
  code: string;
  name: string;
  d: string;
  label: { x: number; y: number; room: number };
}
interface DomShape extends Shape {
  box: { x: number; y: number; w: number; h: number };
}
const MAP = france as unknown as {
  viewBox: number[];
  shapes: Shape[];
  idf: { box: { x: number; y: number; w: number; h: number }; frame: { x: number; y: number; w: number; h: number }; shapes: Shape[] };
  dom: DomShape[];
};

export const MAP_NAMES: Record<string, string> = Object.fromEntries(
  [...MAP.shapes, ...MAP.dom].map((s) => [s.code, s.name]),
);

// The colors live in base.css (--carte-0 to --carte-5), with the rest of the palette.
export const RAMP = ['var(--carte-1)', 'var(--carte-2)', 'var(--carte-3)', 'var(--carte-4)', 'var(--carte-5)'];
export const EMPTY = 'var(--carte-0)';
const LABEL_ROOM = 10.5;
// Classes from this index up are light: their numbers are deep blue, the others white.
export const LIGHT_FROM = 2;

// Five classes from the quantiles of the non zero counts, rounded to readable bounds.
export function makeClasses(values: number[]): number[] {
  const v = values.filter((x) => x > 0).sort((a, b) => a - b);
  if (!v.length) return [2, 3, 4, 5];
  const q = (p: number) => v[Math.min(v.length - 1, Math.floor(p * v.length))];
  const nice = (x: number) => (x <= 10 ? x : x <= 50 ? Math.round(x / 5) * 5 : Math.round(x / 10) * 10);
  const bounds: number[] = [];
  for (const p of [0.2, 0.4, 0.6, 0.8]) {
    const b = Math.max(nice(q(p)), (bounds.at(-1) ?? 1) + 1);
    bounds.push(b);
  }
  return bounds; // class k holds values in [bounds[k-1], bounds[k]) ; class 0 starts at 1
}

export function classOf(n: number, bounds: number[]): number {
  if (!n) return -1;
  let k = 0;
  while (k < bounds.length && n >= bounds[k]) k++;
  return k;
}

export function classLabels(bounds: number[]): string[] {
  const out: string[] = [];
  let lo = 1;
  for (const b of bounds) {
    out.push(b - 1 <= lo ? `${lo}` : `${lo} à ${b - 1}`);
    lo = b;
  }
  out.push(`${lo} et plus`);
  return out;
}

interface Props {
  counts: Record<string, number>;
  bounds: number[];
  selected: string | null;
  // false on the firm pages: the map is a drawing, doubled by the nomenclature; no link, no tab stop.
  linked?: boolean;
  // Second line of the tooltip, from the count of the department.
  describe?: (n: number) => string;
  // A department lit from outside (hover on the nomenclature).
  lit?: string | null;
}

const describeTenders = (n: number) =>
  n ? `${int(n)} ${plural(n, "appel d'offres ouvert", "appels d'offres ouverts")}` : "Aucun appel d'offres ouvert";

interface Tip {
  code: string;
  x: number;
  y: number;
}

export function FranceMap({ counts, bounds, selected, linked = true, describe = describeTenders, lit = null }: Props) {
  const [tip, setTip] = useState<Tip | null>(null);
  const wrap = useRef<HTMLDivElement>(null);
  const svg = useRef<SVGSVGElement>(null);
  const [, , vw, vh] = MAP.viewBox;

  const klass = (code: string) => classOf(counts[code] ?? 0, bounds);
  const fill = (code: string) => {
    const k = klass(code);
    return k < 0 ? EMPTY : RAMP[k];
  };
  const labelClass = (code: string) => {
    const k = klass(code);
    return k < 0 ? 'lbl lbl-zero' : k < LIGHT_FROM ? 'lbl lbl-white' : 'lbl lbl-deep';
  };

  // Tooltip at the pointer, or at the label point for keyboard focus.
  const place = (code: string, e?: { clientX: number; clientY: number }, at?: { x: number; y: number }) => {
    const box = wrap.current?.getBoundingClientRect();
    const sbox = svg.current?.getBoundingClientRect();
    if (!box || !sbox) return;
    let x: number, y: number;
    if (e) {
      x = e.clientX - box.left;
      y = e.clientY - box.top;
    } else if (at) {
      x = sbox.left - box.left + (at.x / vw) * sbox.width;
      y = sbox.top - box.top + (at.y / vh) * sbox.height;
    } else return;
    setTip({ code, x, y });
  };

  const hot = tip?.code ?? lit;

  const region = (s: Shape, key: string) => {
    const n = counts[s.code] ?? 0;
    if (!linked)
      return (
        <g key={key} className="dept dept-static" onMouseMove={(e) => place(s.code, e)} onMouseLeave={() => setTip(null)}>
          <path d={s.d} style={{ fill: fill(s.code) }} className={n ? undefined : 'zero'} />
        </g>
      );
    const label = `${s.name} (${s.code}), ${n ? `${int(n)} ${plural(n, "appel d'offres ouvert", "appels d'offres ouverts")}` : "aucun appel d'offres ouvert"}`;
    return (
      <a
        key={key}
        href={href.dept(s.code)}
        aria-label={label}
        className="dept"
        onMouseMove={(e) => place(s.code, e)}
        onMouseLeave={() => setTip(null)}
        onFocus={() => place(s.code, undefined, s.label)}
        onBlur={() => setTip(null)}
      >
        <path d={s.d} style={{ fill: fill(s.code) }} className={counts[s.code] ? undefined : 'zero'} />
      </a>
    );
  };

  const overlay = (shapes: Shape[]) =>
    shapes
      .filter((s) => s.code === selected || s.code === hot)
      .map((s) => <path key={`o${s.code}`} d={s.d} className={s.code === selected ? 'dept-on' : 'dept-hot'} />);

  const labels = (shapes: Shape[], always = false) =>
    shapes
      .filter((s) => always || s.label.room >= LABEL_ROOM)
      .map((s) => (
        <text
          key={`l${s.code}`}
          x={s.label.x}
          y={s.label.y}
          className={s.code === selected || s.code === hot ? 'lbl lbl-on' : labelClass(s.code)}
        >
          {s.code}
        </text>
      ));

  const { box: ib, frame } = MAP.idf;
  const tipN = tip ? counts[tip.code] ?? 0 : 0;

  const view = useMemo(() => `0 0 ${vw} ${vh}`, [vw, vh]);

  return (
    <div className="map" ref={wrap}>
      <svg
        ref={svg}
        viewBox={view}
        className="map-svg"
        {...(linked
          ? { role: 'group', 'aria-label': "Carte des départements. Chaque département est un lien vers sa liste d'appels d'offres." }
          : { 'aria-hidden': true })}
      >
        <g className="metro">
          {MAP.shapes.map((s) => region(s, s.code))}
          {overlay(MAP.shapes)}
        </g>
        <rect x={frame.x - 2} y={frame.y - 2} width={frame.w + 4} height={frame.h + 4} className="inset-frame" />
        <line x1={ib.x + ib.w} y1={ib.y + ib.h} x2={frame.x - 2} y2={frame.y - 2} className="inset-leader" />
        <g className="labels" aria-hidden="true">
          {labels(MAP.shapes)}
        </g>

        <g className="inset">
          <rect x={ib.x} y={ib.y} width={ib.w} height={ib.h} className="inset-box" />
          <text x={ib.x + 10} y={ib.y + 20} className="inset-title idf-long" aria-hidden="true">
            {copy.planche.idf.toUpperCase()}
          </text>
          <text x={ib.x + 10} y={ib.y + 28} className="inset-title idf-short" aria-hidden="true">
            {copy.planche.idfShort.toUpperCase()}
          </text>
          {MAP.idf.shapes.map((s) => region(s, `i${s.code}`))}
          {overlay(MAP.idf.shapes)}
          <g className="labels labels-inset" aria-hidden="true">
            {labels(MAP.idf.shapes, true)}
          </g>
        </g>

        {MAP.dom.map((s) => (
          <g key={`d${s.code}`} className="inset">
            <rect x={s.box.x} y={s.box.y} width={s.box.w} height={s.box.h} className="inset-box" />
            <text x={s.box.x + 10} y={s.box.y + 22} className="inset-title inset-title-dom" aria-hidden="true">
              <tspan className="inset-code">{s.code}</tspan>
              <tspan className="dom-name"> {s.name.toUpperCase()}</tspan>
            </text>
            {region(s, s.code)}
            {overlay([s])}
          </g>
        ))}
      </svg>
      {tip && (
        <div className="map-tip" style={{ left: tip.x, top: tip.y }} role="presentation">
          <strong>
            {MAP_NAMES[tip.code]} <span className="num">{tip.code}</span>
          </strong>
          <span>{describe(tipN)}</span>
        </div>
      )}
    </div>
  );
}
