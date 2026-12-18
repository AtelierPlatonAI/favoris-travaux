// Shapes of the JSON files described in CONTRACT.md ("JSON read by the site").

export interface DeptCount {
  code: string;
  name: string;
  tenders: number;
  lots: number;
}

export interface ModelStats {
  test_queries: number;
  test_period: string;
  top1: number;
  top5: number;
  top10: number;
  incumbent_top5: number;
  recall: number;
  firms: number;
  contracts: number;
}

export interface Meta {
  generated_at: string;
  // Day the notices were downloaded from BOAMP; "" in older files.
  notices_date: string;
  history_until: string;
  open_tenders: number;
  open_lots: number;
  departments: DeptCount[];
  model: ModelStats;
  sample?: boolean;
}

export interface TenderIndexEntry {
  id: string;
  dept: string;
  title: string;
  buyer: string;
  deadline: string;
  lots: number;
}

export interface Reasons {
  buyer_wins: number | null;
  buyer_last_year: number | null;
  dept_trade_wins: number | null;
  similar_wins: number | null;
  total_wins: number | null;
}

export interface Evidence {
  title: string;
  year: number | null;
  same_buyer: boolean;
}

export interface Favorite {
  siren: string;
  name: string;
  p: number;
  reasons: Reasons | null;
  evidence: Evidence[];
}

export interface Lot {
  n: number;
  title: string;
  cpv: string;
  confidence: number | null;
  favorites: Favorite[];
}

export interface Tender {
  id: string;
  title: string;
  buyer: string;
  buyer_siren: string;
  published: string;
  deadline: string;
  url: string;
  procedure: string;
  trades: string[];
  buyer_known: boolean;
  lots: Lot[];
}

export interface DeptFile {
  code: string;
  name: string;
  tenders: Tender[];
}

export interface FirmRef {
  siren: string;
  name: string;
}

export interface ScoreCase {
  id: string;
  title: string;
  lot: string;
  buyer: string;
  dept: string;
  published: string;
  awarded: string;
  favorites: FirmRef[];
  winner: FirmRef | null;
  rank: number | null;
}

export interface Scoreboard {
  summary: { n: number; top1: number; top5: number; top10: number; incumbent_top5: number; period: string };
  cases: ScoreCase[];
}
