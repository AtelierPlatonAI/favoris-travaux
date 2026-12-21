// Client side firm search. The index is prepared once per list: every keystroke is a plain scan of short strings
// (about 5 ms for 51,000 firms).
import { nameKey } from '../lib/format';
import type { FirmIndexEntry } from '../lib/types';

interface Keyed {
  f: FirmIndexEntry;
  // " WORD WORD ": a typed word must start a word of the name, so it is searched with a leading space.
  key: string;
}

const prepared = new WeakMap<FirmIndexEntry[], Keyed[]>();

function prepare(list: FirmIndexEntry[]): Keyed[] {
  let k = prepared.get(list);
  if (!k) {
    // Sorted by wins, as firms.json, whatever the file says.
    k = [...list].sort((a, b) => b.wins - a.wins).map((f) => ({ f, key: ` ${nameKey(f.name)} ` }));
    prepared.set(list, k);
  }
  return k;
}

// Builds the index ahead of the first keystroke.
export const warm = (list: FirmIndexEntry[]): void => void prepare(list);

export interface Hits {
  n: number;
  hits: FirmIndexEntry[];
}

// True when the query is long enough to search.
export function isActive(q: string): boolean {
  const k = nameKey(q);
  return k.replace(/ /g, '').length >= 2;
}

export function searchFirms(list: FirmIndexEntry[], q: string, max = 20): Hits {
  const words = nameKey(q).split(' ').filter(Boolean);
  if (!words.length) return { n: 0, hits: [] };
  const digits = q.replace(/\s+/g, '');
  const bySiren = /^\d+$/.test(digits) ? digits : '';
  const needles = words.map((w) => ` ${w}`);
  const hits: FirmIndexEntry[] = [];
  let n = 0;
  for (const { f, key } of prepare(list)) {
    let ok = true;
    for (const w of needles)
      if (!key.includes(w)) {
        ok = false;
        break;
      }
    if (!ok && bySiren) ok = f.siren.startsWith(bySiren);
    if (!ok) continue;
    n += 1;
    if (hits.length < max) hits.push(f);
  }
  return { n, hits };
}
