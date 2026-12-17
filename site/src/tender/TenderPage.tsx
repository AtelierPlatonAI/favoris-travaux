import { useEffect } from 'react';
import { loadDept, loadIndex, useLoad } from '../lib/data';
import { href } from '../lib/router';
import { SITE_NAME } from '../lib/copy';
import type { Meta } from '../lib/types';
import { LoadError, Loading } from '../components/Status';
import { MAP_NAMES } from '../home/FranceMap';
import { TenderPanel } from './TenderPanel';

// #/ao/<id>: the panel alone, fully open, shareable.
export function TenderPage({ id, meta }: { id: string; meta: Meta | null }) {
  const index = useLoad('index', loadIndex);
  const entry = index.status === 'ready' ? index.data.find((t) => t.id === id) : undefined;
  const code = entry?.dept ?? null;
  const file = useLoad(code ? `dept/${code}` : null, () => loadDept(code!));
  const tender = file.status === 'ready' ? file.data.tenders.find((t) => t.id === id) : undefined;
  const deptName = (code && (meta?.departments.find((d) => d.code === code)?.name || MAP_NAMES[code])) || '';

  useEffect(() => {
    if (tender) document.title = `${tender.buyer} : les 5 favoris | ${SITE_NAME}`;
  }, [tender]);

  let body;
  if (index.status === 'error') body = <LoadError what="index" error={index.error} compact />;
  else if (index.status === 'loading') body = <Loading label="Chargement de l'appel d'offres." />;
  else if (!entry) body = <Gone id={id} />;
  else if (file.status === 'error') body = <LoadError what="dept" error={file.error} compact />;
  else if (file.status === 'loading') body = <Loading label="Chargement de l'appel d'offres." />;
  else if (!tender) body = <Gone id={id} />;
  else body = <TenderPanel tender={tender} full />;

  return (
    <section className="wrap tender-page">
      <p className="crumb">
        {code ? (
          <a href={href.dept(code)}>
            <span aria-hidden="true">← </span>
            {deptName} <span className="mono">{code}</span>
          </a>
        ) : (
          <a href={href.home}>
            <span aria-hidden="true">← </span>Carte
          </a>
        )}
        <span className="mono crumb-id">Avis {id}</span>
      </p>
      {body}
    </section>
  );
}

function Gone({ id }: { id: string }) {
  return (
    <div className="empty-block">
      <p className="empty">
        L'appel d'offres <span className="mono">{id}</span> ne fait pas partie des appels d'offres ouverts aujourd'hui. Sa date limite est
        peut-être passée.
      </p>
      <p>
        <a href={href.home}>Revenir à la carte</a>
      </p>
    </div>
  );
}
