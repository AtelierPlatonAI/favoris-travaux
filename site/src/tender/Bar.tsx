// Common linear scale for the tender cards: the bar is full length at P_CAP and above.
// Nine favorites in ten are under 11 %, one in a hundred above 25 %.
export const P_CAP = 0.3;

// A thin probability bar, under the text, never behind it.
export function Bar({ p, scale = P_CAP, large = false }: { p: number; scale?: number; large?: boolean }) {
  const ratio = Math.max(0, Math.min(1, p / scale));
  return (
    <span className={large ? 'bar bar-l' : 'bar'} aria-hidden="true">
      <span style={{ width: `${(ratio * 100).toFixed(2)}%` }} />
    </span>
  );
}
