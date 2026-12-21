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

// Firm pages (CONTRACT.md, "Firm pages").

export type DriverFamily = 'text' | 'buyer' | 'local' | 'profile';

export interface FirmIndexEntry {
  siren: string;
  name: string;
  dept: string;
  wins: number;
  top10: number;
  top1: number;
}

export interface FirmIndex {
  generated_at: string;
  firms: FirmIndexEntry[];
}

export interface FirmYear {
  year: number;
  wins: number;
}

export interface FirmDept {
  code: string;
  wins: number;
}

export interface FirmTrade {
  cpv4: string;
  label: string;
  wins: number;
  share: number;
}

export interface FirmBuyer {
  siren: string;
  name: string;
  wins: number;
  last: string;
}

export interface FirmPartner {
  siren: string;
  name: string;
  together: number;
}

export interface FirmProfile {
  wins: number;
  wins_24m: number;
  first: string;
  last: string;
  main_dept: string;
  years: FirmYear[];
  depts: FirmDept[];
  trades: FirmTrade[];
  buyers: FirmBuyer[];
  partners: FirmPartner[];
  amount_median: number | null;
}

export interface Driver {
  family: DriverFamily;
  share: number;
}

export interface LotFacts {
  buyer_wins: number | null;
  buyer_last_year: number | null;
  dept_trade_wins: number | null;
  region_trade_wins: number | null;
  similar_wins: number | null;
  trade_share: number | null;
  total_wins: number | null;
}

export interface Ahead {
  siren: string;
  name: string;
  p: number;
}

export interface FirmLot {
  tender: string;
  lot: number;
  title: string;
  lot_title: string;
  buyer: string;
  dept: string;
  published: string;
  deadline: string;
  p: number;
  rank: number;
  candidates: number;
  ahead: Ahead[];
  drivers: Driver[];
  facts: LotFacts;
  evidence: Evidence[];
}

export interface FirmOpen {
  candidate: number;
  top10: number;
  top1: number;
  lots: FirmLot[];
}

export interface SharedBuyer {
  siren: string;
  name: string;
  you: number;
  them: number;
}

export interface SharedMarket {
  dept: string;
  cpv4: string;
  label: string;
  you: number;
  them: number;
}

export interface Competitor {
  siren: string;
  name: string;
  strength: number;
  wins_36m: number;
  shared_buyers: number;
  buyers: SharedBuyer[];
  markets: SharedMarket[];
  ahead_open: number;
  example: { title: string; year: number | null; buyer: string } | null;
}

export interface FirmFile {
  siren: string;
  name: string;
  hidden: boolean;
  generated_at: string;
  history_until: string;
  profile: FirmProfile;
  open: FirmOpen;
  competitors: Competitor[];
}
