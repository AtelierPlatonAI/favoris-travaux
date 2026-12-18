import { useDeferredValue, useId, useMemo, useState } from 'react';
import { copy } from '../lib/copy';
import { loadIndex, useLoad } from '../lib/data';
import { dayShort, fold, int, plural } from '../lib/format';
import { href } from '../lib/router';
import { LoadError } from '../components/Status';
import { MAP_NAMES } from './FranceMap';

const MAX_SHOWN = 40;

export function Search() {
  const [q, setQ] = useState('');
  const query = useDeferredValue(q);
  const id = useId();
  const index = useLoad('index', loadIndex);

  const keyed = useMemo(
    () =>
      index.status === 'ready'
        ? index.data.map((t) => ({ t, key: fold(`${t.title} ${t.buyer} ${t.dept} ${MAP_NAMES[t.dept] ?? ''} ${t.id}`) }))
        : [],
    [index],
  );

  const words = fold(query).split(/\s+/).filter((w) => w.length > 0);
  const active = words.join('').length >= 2;
  const hits = useMemo(() => (active ? keyed.filter((k) => words.every((w) => k.key.includes(w))) : []), [keyed, query]);

  return (
    <div className="search" role="search">
      <label htmlFor={id} className="cote">
        {copy.searchLabel}
      </label>
      <div className="search-field">
        <svg className="search-icon" viewBox="0 0 20 20" aria-hidden="true">
          <circle cx="8.5" cy="8.5" r="5.75" fill="none" stroke="currentColor" strokeWidth="1.5" />
          <path d="M12.8 12.8 17 17" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        </svg>
        <input
          id={id}
          type="search"
          className="search-input"
          placeholder={copy.home.search}
          aria-describedby={active ? `${id}-n` : undefined}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          autoComplete="off"
          spellCheck={false}
        />
      </div>
      {index.status === 'error' && active && <LoadError what="index" error={index.error} compact />}
      {active && index.status === 'ready' && (
        <div className="search-results">
          <p id={`${id}-n`} className="search-count" aria-live="polite">
            {hits.length
              ? `${int(hits.length)} ${plural(hits.length, "appel d'offres", "appels d'offres")}${hits.length > MAX_SHOWN ? `, les ${MAX_SHOWN} premiers par date limite` : ''}`
              : `Aucun appel d'offres ouvert ne correspond à «\u00a0${q.trim()}\u00a0».`}
          </p>
          {hits.length > 0 && (
            <ul>
              {hits.slice(0, MAX_SHOWN).map(({ t }) => (
                <li key={t.id}>
                  <a href={href.tender(t.id)}>
                    <span className="sr-title">{t.title || "Appel d'offres sans intitulé"}</span>
                    <span className="sr-meta">
                      <span className="num">{t.dept}</span> {t.buyer}
                    </span>
                    <span className="sr-date num">{dayShort(t.deadline)}</span>
                  </a>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
