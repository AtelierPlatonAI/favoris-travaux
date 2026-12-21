// French formatting helpers. NBSP before "%" and ":" as French typography requires.
export const NBSP = '\u00a0';
// Narrow no-break space, before "%".
export const NNBSP = '\u202f';

const intFmt = new Intl.NumberFormat('fr-FR');
const dayFmt = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Europe/Paris' });
const dayNoYearFmt = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short', timeZone: 'Europe/Paris' });
const timeFmt = new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Paris' });
const dateOnlyFmt = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });

export const int = (n: number): string => intFmt.format(n);

// 0.367 -> "37"
export const pct = (p: number): string => String(Math.round(p * 100));
// 0.367 -> "37 %"
export const pctLabel = (p: number): string => `${pct(p)}${NNBSP}%`;

function parse(iso: string): Date | null {
  if (!iso) return null;
  // Date-only strings are calendar days, not instants.
  const d = new Date(/^\d{4}-\d{2}-\d{2}$/.test(iso) ? `${iso}T00:00:00Z` : iso);
  return Number.isNaN(d.getTime()) ? null : d;
}

export function day(iso: string): string {
  const d = parse(iso);
  if (!d) return '';
  return (/^\d{4}-\d{2}-\d{2}$/.test(iso) ? dateOnlyFmt : dayFmt).format(d);
}

export function dayShort(iso: string): string {
  const d = parse(iso);
  return d ? dayNoYearFmt.format(d) : '';
}

export function time(iso: string): string {
  const d = parse(iso);
  if (!d || /^\d{4}-\d{2}-\d{2}$/.test(iso)) return '';
  return timeFmt.format(d).replace(':', `${NBSP}h${NBSP}`);
}

// True when the deadline is less than 3 days away (and not past).
export function isUrgent(iso: string, now = Date.now()): boolean {
  const d = parse(iso);
  if (!d) return false;
  const left = d.getTime() - now;
  return left >= 0 && left < 3 * 24 * 3600 * 1000;
}

// True when the deadline is over. The site is rebuilt once a night: a tender can close during the day.
export function isPast(iso: string, now = Date.now()): boolean {
  const d = parse(iso);
  return d != null && d.getTime() < now;
}

export const plural = (n: number, one: string, many: string): string => (n > 1 ? many : one);

// Accent and case insensitive search key.
export const fold = (s: string): string =>
  s
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/œ/g, 'oe')
    .replace(/['’]/g, ' ');

export const lotNumber = (n: number): string => String(n).padStart(2, '0');

// "329338883" -> "329 338 883", with no-break spaces.
export const sirenLabel = (s: string): string => (/^\d{9}$/.test(s) ? s.replace(/(\d{3})(\d{3})(\d{3})/, `$1${NBSP}$2${NBSP}$3`) : s);

// Search key of a firm name: no accents, capitals, punctuation as spaces, single spaces.
export const nameKey = (s: string): string =>
  s
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toUpperCase()
    .replace(/Œ/g, 'OE')
    .replace(/Æ/g, 'AE')
    .replace(/[^A-Z0-9]+/g, ' ')
    .trim();

// "Rhône (69)", or the code alone when the name is unknown.
export const deptLabel = (code: string, name: string | undefined): string =>
  code ? (name ? `${name} (${code})` : code) : '';

const euroFmt = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 0 });
export const euros = (n: number): string => `${euroFmt.format(n)}${NBSP}€`;
