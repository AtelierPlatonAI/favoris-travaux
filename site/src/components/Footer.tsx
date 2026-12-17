import { copy } from '../lib/copy';
import { day } from '../lib/format';
import type { Meta } from '../lib/types';

export function Footer({ meta }: { meta: Meta | null }) {
  return (
    <footer className="site-footer">
      <div className="wrap site-footer-row">
        <p>{copy.footer}</p>
        {meta?.generated_at && (
          <p className="mono footer-date">
            Calcul du <time dateTime={meta.generated_at}>{day(meta.generated_at)}</time>
          </p>
        )}
      </div>
    </footer>
  );
}
