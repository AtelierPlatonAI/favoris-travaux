// Minimal hash router: #/, #/dept/59, #/ao/26-122107, #/entreprises, #/entreprise/329338883, #/verification, #/methode.
import { useEffect, useState } from 'react';

export type Route =
  | { name: 'home'; dept: string | null }
  | { name: 'tender'; id: string }
  | { name: 'firms' }
  | { name: 'firm'; siren: string }
  | { name: 'verification' }
  | { name: 'method' }
  | { name: 'notfound' };

export function parseHash(hash: string): Route {
  const path = hash.replace(/^#/, '').replace(/\/+$/, '') || '/';
  const parts = path.split('/').filter(Boolean).map((p) => {
    try {
      return decodeURIComponent(p);
    } catch {
      return p;
    }
  });
  if (parts.length === 0) return { name: 'home', dept: null };
  if (parts[0] === 'dept' && parts.length === 2) return { name: 'home', dept: parts[1].toUpperCase() };
  if (parts[0] === 'ao' && parts.length === 2) return { name: 'tender', id: parts[1] };
  if (parts[0] === 'entreprises' && parts.length === 1) return { name: 'firms' };
  if (parts[0] === 'entreprise' && parts.length === 2) return { name: 'firm', siren: parts[1].replace(/\s+/g, '') };
  if (parts[0] === 'verification' && parts.length === 1) return { name: 'verification' };
  if (parts[0] === 'methode' && parts.length === 1) return { name: 'method' };
  return { name: 'notfound' };
}

export const href = {
  home: '#/',
  dept: (code: string) => `#/dept/${encodeURIComponent(code)}`,
  tender: (id: string) => `#/ao/${encodeURIComponent(id)}`,
  firms: '#/entreprises',
  firm: (siren: string) => `#/entreprise/${encodeURIComponent(siren)}`,
  verification: '#/verification',
  method: '#/methode',
};

export function useRoute(): Route {
  const [route, setRoute] = useState(() => parseHash(window.location.hash));
  useEffect(() => {
    const onChange = () => setRoute(parseHash(window.location.hash));
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  }, []);
  return route;
}

export const reducedMotion = (): boolean =>
  typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
