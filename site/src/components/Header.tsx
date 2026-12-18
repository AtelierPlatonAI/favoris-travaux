import { copy } from '../lib/copy';
import { href, type Route } from '../lib/router';

export function Header({ route, sample }: { route: Route; sample: boolean }) {
  const current = route.name === 'home' || route.name === 'tender' ? 'map' : route.name;
  const link = (key: 'map' | 'verification' | 'method', to: string, label: string) => (
    <a href={to} className="nav-link" aria-current={current === key ? 'page' : undefined}>
      {label}
    </a>
  );
  return (
    <>
      <a className="skip" href="#contenu" onClick={(e) => {
        e.preventDefault();
        document.getElementById('contenu')?.focus();
      }}>
        Aller au contenu
      </a>
      {sample && (
        <div className="sample-banner" role="note">
          {copy.sample}
        </div>
      )}
      <header className="site-header">
        <div className="wrap site-header-row">
          <a href={href.home} className="brand" aria-label="Favoris travaux, accueil">
            <svg className="brand-mark" viewBox="0 0 32 32" aria-hidden="true">
              <rect x="1" y="1" width="30" height="30" rx="2" fill="#FFFFFF" />
              <rect x="1" y="1" width="30" height="10" rx="2" fill="#1D43A6" />
              <rect x="1" y="7" width="30" height="4" fill="#1D43A6" />
              <rect x="6" y="16" width="20" height="5" fill="#FFC800" />
              <rect x="6" y="24" width="12" height="3" fill="#C3D2EC" />
            </svg>
            <span>Favoris travaux</span>
          </a>
          <nav aria-label="Navigation principale" className="nav">
            {link('map', href.home, copy.nav.map)}
            {link('verification', href.verification, copy.nav.verification)}
            {link('method', href.method, copy.nav.method)}
          </nav>
        </div>
      </header>
    </>
  );
}
