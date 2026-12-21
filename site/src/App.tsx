import { useEffect } from 'react';
import { loadMeta, useLoad } from './lib/data';
import { href, useRoute } from './lib/router';
import { SITE_NAME } from './lib/copy';
import { Header } from './components/Header';
import { Footer } from './components/Footer';
import { LoadError } from './components/Status';
import { Home } from './home/Home';
import { TenderPage } from './tender/TenderPage';
import { Verification } from './verification/Verification';
import { Method } from './method/Method';
import { FirmSearch } from './firms/FirmSearch';
import { FirmPage } from './firms/FirmPage';

export function App() {
  const route = useRoute();
  const meta = useLoad('meta', loadMeta);
  const m = meta.status === 'ready' ? meta.data : null;

  useEffect(() => {
    const titles: Record<string, string> = {
      verification: `On vérifie | ${SITE_NAME}`,
      method: `Méthode | ${SITE_NAME}`,
      firms: `Entreprises | ${SITE_NAME}`,
      notfound: `Page introuvable | ${SITE_NAME}`,
    };
    if (route.name in titles) document.title = titles[route.name];
    else if (route.name === 'home' && !route.dept) document.title = `${SITE_NAME} : qui est favori pour chaque appel d'offres de travaux ?`;
  }, [route]);

  // A new page starts at the top, except the department list, which scrolls itself.
  useEffect(() => {
    if (route.name !== 'home' || !route.dept) window.scrollTo(0, 0);
    // A link from one firm (or tender) to another changes the page too.
  }, [route.name, route.name === 'firm' ? route.siren : route.name === 'tender' ? route.id : '']);

  let page;
  if (meta.status === 'error') page = <LoadError what="meta" error={meta.error} />;
  else if (route.name === 'home') page = <Home meta={m} dept={route.dept} />;
  else if (route.name === 'tender') page = <TenderPage id={route.id} meta={m} />;
  else if (route.name === 'firms') page = <FirmSearch meta={m} />;
  else if (route.name === 'firm') page = <FirmPage key={route.siren} siren={route.siren} meta={m} />;
  else if (route.name === 'verification') page = <Verification />;
  else if (route.name === 'method') page = <Method meta={m} />;
  else
    page = (
      <section className="wrap notice-page">
        <h1 className="display">Page introuvable</h1>
        <div className="note">
          <p className="note-title">Cette adresse ne correspond à aucune page du site.</p>
          <p>
            <a href={href.home} className="link-arrow">
              Revenir à la carte
            </a>
          </p>
        </div>
      </section>
    );

  return (
    <>
      <Header route={route} sample={m?.sample === true} />
      <main id="contenu" tabIndex={-1}>{page}</main>
      <Footer meta={m} />
    </>
  );
}
