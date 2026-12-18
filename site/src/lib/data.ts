// Loading of the JSON files, with a memo cache and defensive normalisation:
// real pipeline output may carry nulls or missing arrays, the UI must never crash on them.
import { useEffect, useState } from 'react';
import type { DeptFile, Favorite, Lot, Meta, ScoreCase, Scoreboard, Tender, TenderIndexEntry } from './types';

export class NotFoundError extends Error {}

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
    name: str(f.name) || 'Entreprise sans nom',
    p: num(f.p) ?? 0,
    reasons: r && {
      buyer_wins: num(r.buyer_wins),
      buyer_last_year: num(r.buyer_last_year),
      dept_trade_wins: num(r.dept_trade_wins),
      similar_wins: num(r.similar_wins),
      total_wins: num(r.total_wins),
    },
    evidence: arr<unknown>(f.evidence)
      .map((e) => obj(e))
      .filter((e) => str(e.title))
      .slice(0, 2)
      .map((e) => ({ title: str(e.title), year: num(e.year), same_buyer: e.same_buyer === true })),
  };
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
    return { siren: str(o.siren), name: str(o.name) || 'Entreprise sans nom' };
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
