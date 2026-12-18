import { useMemo, useState } from 'react';
import { copy } from '../lib/copy';
import { loadDept, NotFoundError, useLoad } from '../lib/data';
import type { Meta } from '../lib/types';
import { LoadError, Loading } from '../components/Status';
import { TenderPanel } from '../tender/TenderPanel';
import { MAP_NAMES } from './FranceMap';

type Sort = 'deadline' | 'published';

export function DeptSection({ code, meta }: { code: string; meta: Meta | null }) {
  const listed = meta?.departments.find((d) => d.code === code);
  const known = !!listed || code in MAP_NAMES;
  // Wait for meta so that the name and count are known, then always try the file:
  // a department missing from meta simply ends in the empty state.
  const file = useLoad(meta ? `dept/${code}` : null, () => loadDept(code));
  const [sort, setSort] = useState<Sort>('deadline');

  const name = (file.status === 'ready' && file.data.name) || listed?.name || MAP_NAMES[code] || `Département ${code}`;
  const tenders = useMemo(() => {
    if (file.status !== 'ready') return [];
    const list = [...file.data.tenders];
    if (sort === 'deadline') list.sort((a, b) => a.deadline.localeCompare(b.deadline));
    else list.sort((a, b) => b.published.localeCompare(a.published) || a.deadline.localeCompare(b.deadline));
    return list;
  }, [file, sort]);

  const empty =
    (file.status === 'error' && (file.error instanceof NotFoundError || !listed)) || (file.status === 'ready' && !file.data.tenders.length);
  const n = file.status === 'ready' ? file.data.tenders.length : listed?.tenders ?? 0;

  if (!known && !listed && empty) {
    return (
      <section className="wrap dept-section">
        <div className="section-head">
          <h2 className="title section-title">Département {code}</h2>
        </div>
        <p className="note">Ce code ne correspond à aucun département.</p>
      </section>
    );
  }

  return (
    <section className="wrap dept-section" aria-labelledby="dept-titre">
      <div className="section-head">
        <h2 id="dept-titre" className="title section-title">
          {copy.dept.title(name, empty ? 0 : n)}
        </h2>
        {!empty && n > 1 && (
          <div className="sort" role="group" aria-label="Trier les appels d'offres">
            <span className="cote">{copy.sortLabel}</span>
            <div className="segs">
              {(['deadline', 'published'] as Sort[]).map((s) => (
                <button key={s} type="button" className="seg" aria-pressed={sort === s} onClick={() => setSort(s)}>
                  {s === 'deadline' ? copy.dept.sortDeadline : copy.dept.sortPublished}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
      {empty ? (
        <p className="note">{copy.dept.empty}</p>
      ) : file.status === 'error' ? (
        <LoadError what="dept" error={file.error} compact />
      ) : file.status === 'loading' ? (
        <Loading label="Chargement des appels d'offres du département." />
      ) : (
        <ol className="tender-list">
          {tenders.map((t) => (
            <li key={t.id}>
              <TenderPanel tender={t} />
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
