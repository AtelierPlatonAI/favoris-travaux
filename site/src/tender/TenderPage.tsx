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
      <div className="crumb">
        {code ? (
          <a href={href.dept(code)} className="link-arrow link-back">
            <span>
              {deptName} <span className="num">{code}</span>
            </span>
          </a>
        ) : (
          <a href={href.home} className="link-arrow link-back">
            Carte
          </a>
        )}
        <span className="cote">Avis {id}</span>
      </div>
      {body}
    </section>
  );
}

function Gone({ id }: { id: string }) {
  return (
    <div className="note">
      <p className="note-title">
        L'appel d'offres <span className="num">{id}</span> ne fait pas partie des appels d'offres ouverts aujourd'hui.
      </p>
      <p>Sa date limite est peut-être passée.</p>
      <p>
        <a href={href.home} className="link-arrow">
          Revenir à la carte
        </a>
      </p>
    </div>
  );
}
