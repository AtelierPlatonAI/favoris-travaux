import { copy } from '../lib/copy';
import { href, type Route } from '../lib/router';

export const ATELIER_URL = 'https://atelier-platon.ai';

// The mark: a small blueprint sheet, thin white frame, one yellow stroke.
export function BrandMark({ className = 'brand-mark' }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" aria-hidden="true">
      <rect width="24" height="24" rx="2" fill="#10428E" />
      <rect x="3.5" y="3.5" width="17" height="17" fill="none" stroke="#FFFFFF" strokeOpacity="0.7" strokeWidth="1" />
      <path d="M7 8.5h10M7 12h7" stroke="#FFFFFF" strokeWidth="1.2" />
      <path d="M7 16h6" stroke="#F4C20D" strokeWidth="2.2" />
    </svg>
  );
}

export function Header({ route, sample }: { route: Route; sample: boolean }) {
  const current =
    route.name === 'home' || route.name === 'tender' ? 'map' : route.name === 'firm' || route.name === 'firms' ? 'firms' : route.name;
  const link = (key: 'map' | 'firms' | 'verification' | 'method', to: string, label: string) => (
    <a href={to} className="nav-link" aria-current={current === key ? 'page' : undefined}>
      {label}
    </a>
  );
  return (
    <>
      <a
        className="skip"
        href="#contenu"
        onClick={(e) => {
          e.preventDefault();
          document.getElementById('contenu')?.focus();
        }}
      >
        Aller au contenu
      </a>
      {sample && (
        <div className="sample-banner" role="note">
          <span className="cote">{copy.sample}</span>
        </div>
      )}
      <header className="site-header">
        <div className="wrap site-header-row">
          <a href={href.home} className="brand" aria-label="Favoris travaux, accueil">
            <BrandMark />
            <span>Favoris travaux</span>
          </a>
          <nav aria-label="Navigation principale" className="nav">
            {link('map', href.home, copy.nav.map)}
            {link('firms', href.firms, copy.nav.firms)}
            {link('verification', href.verification, copy.nav.verification)}
            {link('method', href.method, copy.nav.method)}
            <a href={ATELIER_URL} className="btn btn-small">
              {copy.nav.atelier}
            </a>
          </nav>
        </div>
      </header>
    </>
  );
}
