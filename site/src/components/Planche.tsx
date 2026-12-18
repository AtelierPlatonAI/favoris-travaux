import type { ReactNode } from 'react';

export interface Cell {
  label: string;
  value: ReactNode;
  wide?: boolean;
}

// Title block of a sheet: a row of cells, a label in cote and a value.
export function Cartouche({ cells }: { cells: Cell[] }) {
  // On phones the block has 2 columns: a lone last cell takes the full row.
  const narrow = cells.filter((c) => !c.wide).length;
  return (
    <dl className="cartouche">
      {cells.map((c, i) => (
        <div key={c.label} className={c.wide ? 'wide' : narrow % 2 === 1 && i === cells.length - 1 ? 'odd-last' : undefined}>
          <dt className="cote">{c.label}</dt>
          <dd>{c.value}</dd>
        </div>
      ))}
    </dl>
  );
}

// A drafting sheet: blue, a thin frame, the drawing, then its title block.
export function Planche({
  children,
  cells,
  className,
  label,
}: {
  children: ReactNode;
  cells: Cell[];
  className?: string;
  label?: string;
}) {
  return (
    <figure className={`planche ${className ?? ''}`} aria-label={label}>
      <div className="planche-frame">
        <div className="planche-draw">{children}</div>
        <figcaption>
          <Cartouche cells={cells} />
        </figcaption>
      </div>
    </figure>
  );
}
