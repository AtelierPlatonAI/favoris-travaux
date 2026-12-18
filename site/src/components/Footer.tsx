import { copy } from '../lib/copy';
import { day } from '../lib/format';
import type { Meta } from '../lib/types';
import { ATELIER_URL, BrandMark } from './Header';

export function Footer({ meta }: { meta: Meta | null }) {
  return (
    <footer className="site-footer">
      <div className="wrap site-footer-row">
        <div>
          <p className="footer-brand">
            <BrandMark />
            <span>
              {copy.atelier.tool}{' '}
              <a href={ATELIER_URL} className="prose-link">
                atelier-platon.ai
              </a>
            </span>
          </p>
          <p className="footer-text">{copy.footer}</p>
        </div>
        <div className="footer-side">
          {meta?.generated_at && (
            <p className="num">
              Calcul du <time dateTime={meta.generated_at}>{day(meta.generated_at)}</time>
            </p>
          )}
          <a href={ATELIER_URL} className="btn btn-small">
            {copy.nav.atelier}
          </a>
        </div>
      </div>
    </footer>
  );
}
