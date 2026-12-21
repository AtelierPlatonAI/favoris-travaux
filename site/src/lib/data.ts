// Loading of the JSON files, with a memo cache and defensive normalisation:
// real pipeline output may carry nulls or missing arrays, the UI must never crash on them.
import { useEffect, useState } from 'react';
import { copy } from './copy';
import type {
  Ahead,
  Competitor,
  DeptFile,
  Driver,
  DriverFamily,
  Evidence,
  Favorite,
  FirmFile,
  FirmIndex,
  FirmIndexEntry,
  FirmLot,
  Lot,
  Meta,
  ScoreCase,
  Scoreboard,
  Tender,
  TenderIndexEntry,
} from './types';

export class NotFoundError extends Error {}

// A firm whose SIRENE identity is not diffusible: its name is never shown and it has no link.
export const HIDDEN_NAME = 'Entreprise non diffusible';
// A name is not diffusible only when it says so (the raw cache value is "[NON-DIFFUSIBLE]"). An empty name means
// an unknown name, never a hidden firm: it shows as "SIREN <siren>". The one exception is `ahead` in firm files
// (see resolveAheadNames), where the contract writes "" for a hidden firm.
const isHiddenName = (name: string): boolean => /NON[-\s]?DIFFUSIBLE/i.test(name);
const shownName = (name: string, siren: string): string => {
  if (isHiddenName(name)) return HIDDEN_NAME;
  // The pipeline writes "SIREN 123456789" for an unknown name: same display as an empty name, spaced the same way.
  if (!name.trim() || /^SIREN\s*\d{9}$/.test(name.trim())) return /^\d{9}$/.test(siren) ? copy.firm.noName(siren) : '';
  return name;
};

// A real SIREN: 9 digits with a valid Luhn key (La Poste, 356000000, is the known exception), never 000000000.
// Same test as pipeline.firms.valid_siren: the pipeline writes no page for the others.
export const validSiren = (siren: string): boolean => {
  if (!/^\d{9}$/.test(siren) || siren === '000000000') return false;
  if (siren === '356000000') return true;
  let total = 0;
  for (let i = 0; i < 9; i++) {
    let d = Number(siren[8 - i]) * (i % 2 ? 2 : 1);
    if (d > 9) d -= 9;
    total += d;
  }
  return total % 10 === 0;
};

// True when the firm has a page: a real SIREN and a diffusible identity.
export const hasFirmPage = (siren: string, name: string): boolean => validSiren(siren) && name !== HIDDEN_NAME;

const cache = new Map<string, Promise<unknown>>();

function fetchJSON(path: string): Promise<unknown> {
  let p = cache.get(path);
  if (!p) {
    p = fetch(`./data/${path}`, { cache: 'no-cache' }).then(async (res) => {
      if (res.status === 404) throw new NotFoundError(path);
      if (!res.ok) throw new Error(`HTTP ${res.status} on ${path}`);
      // Dev servers answer a missing file with the HTML page.
      if ((res.headers.get('content-type') ?? '').includes('text/html')) throw new NotFoundError(path);
      return res.json();
    });
    // Forget failures so that a later visit can retry.
    p.catch(() => cache.delete(path));
    cache.set(path, p);
  }
  return p;
}

const str = (v: unknown): string => (typeof v === 'string' ? v : v == null ? '' : String(v));
const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null);
const arr = <T>(v: unknown): T[] => (Array.isArray(v) ? (v as T[]) : []);
const obj = (v: unknown): Record<string, unknown> => (v && typeof v === 'object' ? (v as Record<string, unknown>) : {});

function normFavorite(raw: unknown): Favorite {
  const f = obj(raw);
  const r = f.reasons && typeof f.reasons === 'object' ? obj(f.reasons) : null;
  return {
    siren: str(f.siren),
    name: shownName(str(f.name), str(f.siren)),
    p: num(f.p) ?? 0,
    reasons: r && {
      buyer_wins: num(r.buyer_wins),
      buyer_last_year: num(r.buyer_last_year),
      dept_trade_wins: num(r.dept_trade_wins),
      similar_wins: num(r.similar_wins),
      total_wins: num(r.total_wins),
    },
    evidence: normEvidence(f.evidence),
  };
}

function normEvidence(v: unknown): Evidence[] {
  return arr<unknown>(v)
    .map((e) => obj(e))
    .filter((e) => str(e.title))
    .slice(0, 2)
    .map((e) => ({ title: str(e.title), year: num(e.year), same_buyer: e.same_buyer === true }));
}

function normLot(raw: unknown): Lot {
  const l = obj(raw);
  const favorites = arr<unknown>(l.favorites).map(normFavorite).sort((a, b) => b.p - a.p).slice(0, 5);
  return { n: num(l.n) ?? 0, title: str(l.title), cpv: str(l.cpv), confidence: num(l.confidence), favorites };
}

function normTender(raw: unknown): Tender {
  const t = obj(raw);
  const lots = arr<unknown>(t.lots).map(normLot);
  return {
    id: str(t.id),
    title: str(t.title),
    buyer: str(t.buyer),
    buyer_siren: str(t.buyer_siren),
    published: str(t.published),
    deadline: str(t.deadline),
    url: str(t.url),
    procedure: str(t.procedure),
    trades: arr<unknown>(t.trades).map(str).filter(Boolean),
    buyer_known: t.buyer_known !== false,
    lots: lots.length ? lots : [{ n: 0, title: '', cpv: '', confidence: null, favorites: [] }],
  };
}

export async function loadMeta(): Promise<Meta> {
  const m = obj(await fetchJSON('meta.json'));
  const model = obj(m.model);
  return {
    generated_at: str(m.generated_at),
    notices_date: str(m.notices_date),
    history_until: str(m.history_until),
    open_tenders: num(m.open_tenders) ?? 0,
    open_lots: num(m.open_lots) ?? 0,
    departments: arr<unknown>(m.departments).map((d) => {
      const o = obj(d);
      return { code: str(o.code), name: str(o.name), tenders: num(o.tenders) ?? 0, lots: num(o.lots) ?? 0 };
    }),
    model: {
      test_queries: num(model.test_queries) ?? 0,
      test_period: str(model.test_period),
      top1: num(model.top1) ?? 0,
      top5: num(model.top5) ?? 0,
      top10: num(model.top10) ?? 0,
      incumbent_top5: num(model.incumbent_top5) ?? 0,
      recall: num(model.recall) ?? 0,
      firms: num(model.firms) ?? 0,
      contracts: num(model.contracts) ?? 0,
    },
    sample: m.sample === true,
  };
}

export async function loadIndex(): Promise<TenderIndexEntry[]> {
  return arr<unknown>(await fetchJSON('tenders.json')).map((raw) => {
    const t = obj(raw);
    return { id: str(t.id), dept: str(t.dept), title: str(t.title), buyer: str(t.buyer), deadline: str(t.deadline), lots: num(t.lots) ?? 1 };
  });
}

export async function loadDept(code: string): Promise<DeptFile> {
  const d = obj(await fetchJSON(`dept/${encodeURIComponent(code)}.json`));
  return { code: str(d.code) || code, name: str(d.name), tenders: arr<unknown>(d.tenders).map(normTender) };
}

export async function loadScoreboard(): Promise<Scoreboard> {
  const s = obj(await fetchJSON('scoreboard.json'));
  const sum = obj(s.summary);
  const firm = (v: unknown) => {
    const o = obj(v);
    return { siren: str(o.siren), name: shownName(str(o.name), str(o.siren)) };
  };
  const cases: ScoreCase[] = arr<unknown>(s.cases).map((raw) => {
    const c = obj(raw);
    const rank = num(c.rank);
    return {
      id: str(c.id),
      title: str(c.title),
      lot: str(c.lot),
      buyer: str(c.buyer),
      dept: str(c.dept),
      published: str(c.published),
      awarded: str(c.awarded),
      favorites: arr<unknown>(c.favorites).slice(0, 5).map(firm),
      winner: c.winner && typeof c.winner === 'object' ? firm(c.winner) : null,
      rank: rank != null && rank >= 1 ? Math.round(rank) : null,
    };
  });
  return {
    summary: {
      n: num(sum.n) ?? cases.length,
      top1: num(sum.top1) ?? 0,
      top5: num(sum.top5) ?? 0,
      top10: num(sum.top10) ?? 0,
      incumbent_top5: num(sum.incumbent_top5) ?? 0,
      period: str(sum.period),
    },
    cases,
  };
}

// ---------- Firm pages ----------

const count = (v: unknown): number => Math.max(0, Math.round(num(v) ?? 0));
const FAMILIES: DriverFamily[] = ['text', 'buyer', 'local', 'profile'];

export async function loadFirmIndex(): Promise<FirmIndex> {
  const raw = obj(await fetchJSON('firms.json'));
  const fields = arr<unknown>(raw.fields).map(str);
  const at = (name: string, fallback: number) => {
    const i = fields.indexOf(name);
    return i >= 0 ? i : fields.length ? -1 : fallback;
  };
  const iSiren = at('siren', 0);
  const iName = at('name', 1);
  const iDept = at('dept', 2);
  const iWins = at('wins', 3);
  const iTop10 = at('top10', 4);
  const iTop1 = at('top1', 5);
  const firms: FirmIndexEntry[] = [];
  for (const r of arr<unknown>(raw.rows)) {
    if (!Array.isArray(r)) continue;
    const siren = str(r[iSiren]);
    if (!/^\d{9}$/.test(siren)) continue;
    const name = str(r[iName]);
    if (isHiddenName(name)) continue; // hidden firms are not listed
    firms.push({ siren, name, dept: str(r[iDept]), wins: count(r[iWins]), top10: count(r[iTop10]), top1: count(r[iTop1]) });
  }
  return { generated_at: str(raw.generated_at), firms };
}

function normLotFacts(v: unknown): FirmLot['facts'] {
  const f = obj(v);
  const n = (x: unknown) => {
    const y = num(x);
    return y != null && y > 0 ? y : null;
  };
  return {
    buyer_wins: n(f.buyer_wins),
    buyer_last_year: n(f.buyer_last_year),
    dept_trade_wins: n(f.dept_trade_wins),
    region_trade_wins: n(f.region_trade_wins),
    similar_wins: n(f.similar_wins),
    trade_share: n(f.trade_share) != null ? Math.min(1, n(f.trade_share)!) : null,
    total_wins: n(f.total_wins),
  };
}

function normDrivers(v: unknown): Driver[] {
  const seen = new Set<DriverFamily>();
  const out: Driver[] = [];
  for (const raw of arr<unknown>(v)) {
    const d = obj(raw);
    const family = str(d.family) as DriverFamily;
    const share = num(d.share);
    if (!FAMILIES.includes(family) || seen.has(family) || share == null || share <= 0) continue;
    seen.add(family);
    out.push({ family, share: Math.min(1, share) });
  }
  return out.sort((a, b) => b.share - a.share);
}

function normFirmLot(raw: unknown): FirmLot {
  const l = obj(raw);
  return {
    tender: str(l.tender),
    lot: count(l.lot),
    title: str(l.title),
    lot_title: str(l.lot_title),
    buyer: str(l.buyer),
    dept: str(l.dept),
    published: str(l.published),
    deadline: str(l.deadline),
    p: Math.max(0, num(l.p) ?? 0),
    rank: Math.max(1, count(l.rank)),
    candidates: count(l.candidates),
    ahead: arr<unknown>(l.ahead)
      .slice(0, 2)
      .map((a): Ahead => {
        const o = obj(a);
        // An empty name stays empty here: loadFirm decides if it is a hidden firm or an unknown name.
        const name = str(o.name);
        return { siren: str(o.siren), name: name.trim() ? shownName(name, str(o.siren)) : '', p: Math.max(0, num(o.p) ?? 0) };
      }),
    drivers: normDrivers(l.drivers),
    facts: normLotFacts(l.facts),
    evidence: normEvidence(l.evidence),
  };
}

function normCompetitor(raw: unknown): Competitor {
  const c = obj(raw);
  const ex = c.example && typeof c.example === 'object' ? obj(c.example) : null;
  return {
    siren: str(c.siren),
    name: str(c.name),
    strength: Math.max(0, Math.min(1, num(c.strength) ?? 0)),
    wins_36m: count(c.wins_36m),
    shared_buyers: count(c.shared_buyers),
    buyers: arr<unknown>(c.buyers)
      .slice(0, 2)
      .map((b) => {
        const o = obj(b);
        return { siren: str(o.siren), name: str(o.name), you: count(o.you), them: count(o.them) };
      }),
    markets: arr<unknown>(c.markets)
      .slice(0, 2)
      .map((m) => {
        const o = obj(m);
        return { dept: str(o.dept), cpv4: str(o.cpv4), label: str(o.label), you: count(o.you), them: count(o.them) };
      }),
    ahead_open: count(c.ahead_open),
    example: ex && str(ex.title) ? { title: str(ex.title), year: num(ex.year), buyer: str(ex.buyer) } : null,
  };
}

// The contract writes "" for a hidden firm in `ahead` and "SIREN <siren>" for an unknown name, but a pipeline that
// writes "" for both must not turn an unknown name into a hidden firm. An empty name is told apart by the SIREN: the
// firm is hidden when its own file says `hidden`. When that file cannot be read, the empty name is taken for a hidden
// firm, as the contract says (the safe side: a name is never shown for a firm that may have asked to be hidden).
async function resolveAheadNames(lots: FirmLot[]): Promise<void> {
  const empty = lots.flatMap((l) => l.ahead).filter((a) => !a.name);
  const sirens = [...new Set(empty.map((a) => a.siren).filter((s) => /^\d{9}$/.test(s)))];
  const hidden = new Map<string, boolean>();
  await Promise.all(
    sirens.map(async (s) => {
      try {
        hidden.set(s, obj(await fetchJSON(`firm/${s}.json`)).hidden === true);
      } catch {
        hidden.set(s, true);
      }
    }),
  );
  for (const a of empty) a.name = hidden.get(a.siren) === false ? copy.firm.noName(a.siren) : HIDDEN_NAME;
}

export async function loadFirm(siren: string): Promise<FirmFile> {
  if (!/^\d{9}$/.test(siren)) throw new NotFoundError(`firm/${siren}.json`);
  const f = obj(await fetchJSON(`firm/${siren}.json`));
  const p = obj(f.profile);
  const o = obj(f.open);
  const hidden = f.hidden === true || isHiddenName(str(f.name));
  const lots = arr<unknown>(o.lots).map(normFirmLot).filter((l) => l.tender).sort((a, b) => b.p - a.p).slice(0, 10);
  await resolveAheadNames(lots);
  return {
    siren: str(f.siren) || siren,
    name: hidden ? '' : str(f.name),
    hidden,
    generated_at: str(f.generated_at),
    history_until: str(f.history_until),
    profile: {
      wins: count(p.wins),
      wins_24m: count(p.wins_24m),
      first: str(p.first),
      last: str(p.last),
      main_dept: str(p.main_dept),
      years: arr<unknown>(p.years)
        .map((y) => {
          const o2 = obj(y);
          return { year: count(o2.year), wins: count(o2.wins) };
        })
        .filter((y) => y.year > 2000)
        .sort((a, b) => a.year - b.year),
      depts: arr<unknown>(p.depts)
        .map((d) => {
          const o2 = obj(d);
          return { code: str(o2.code), wins: count(o2.wins) };
        })
        .filter((d) => d.code && d.wins > 0)
        .sort((a, b) => b.wins - a.wins),
      trades: arr<unknown>(p.trades)
        .map((t) => {
          const o2 = obj(t);
          return { cpv4: str(o2.cpv4), label: str(o2.label), wins: count(o2.wins), share: Math.max(0, Math.min(1, num(o2.share) ?? 0)) };
        })
        .filter((t) => t.wins > 0)
        .slice(0, 6),
      buyers: arr<unknown>(p.buyers)
        .map((b) => {
          const o2 = obj(b);
          return { siren: str(o2.siren), name: str(o2.name), wins: count(o2.wins), last: str(o2.last) };
        })
        .slice(0, 8),
      partners: arr<unknown>(p.partners)
        .map((b) => {
          const o2 = obj(b);
          return { siren: str(o2.siren), name: str(o2.name), together: count(o2.together) };
        })
        .filter((b) => !isHiddenName(b.name))
        .slice(0, 5),
      amount_median: num(p.amount_median) != null && num(p.amount_median)! > 0 ? num(p.amount_median) : null,
    },
    open: {
      candidate: Math.max(count(o.candidate), lots.length),
      top10: count(o.top10),
      top1: count(o.top1),
      lots,
    },
    competitors: arr<unknown>(f.competitors)
      .map(normCompetitor)
      .filter((c) => c.siren && !isHiddenName(c.name))
      .slice(0, 6),
  };
}

export type Loaded<T> = { status: 'loading' } | { status: 'ready'; data: T } | { status: 'error'; error: unknown };

// Runs a loader when its key changes. A null key means nothing to load.
export function useLoad<T>(key: string | null, loader: () => Promise<T>): Loaded<T> {
  const [state, setState] = useState<{ key: string | null; value: Loaded<T> }>({ key: null, value: { status: 'loading' } });
  useEffect(() => {
    if (key == null) return;
    let alive = true;
    setState({ key, value: { status: 'loading' } });
    loader().then(
      (data) => alive && setState({ key, value: { status: 'ready', data } }),
      (error) => alive && setState({ key, value: { status: 'error', error } }),
    );
    return () => {
      alive = false;
    };
    // The loader is tied to the key by the caller.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return state.key === key ? state.value : { status: 'loading' };
}
