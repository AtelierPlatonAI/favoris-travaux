import type { ReactNode } from 'react';

// Common linear scale for the whole site: the stroke is full length at P_CAP and above.
export const P_CAP = 0.5;

// Highlighter stroke behind its children. Its length encodes the probability p.
export function Highlight({ p, scale = P_CAP, className, children }: { p: number; scale?: number; className?: string; children: ReactNode }) {
  const ratio = Math.max(0, Math.min(1, p / scale));
  return (
    <span className={`hl ${className ?? ''}`} style={{ ['--hl' as string]: ratio.toFixed(4) }}>
      <span className="hl-stroke" aria-hidden="true" />
      <span className="hl-text">{children}</span>
    </span>
  );
}
