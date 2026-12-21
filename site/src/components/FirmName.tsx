import { hasFirmPage } from '../lib/data';
import { href } from '../lib/router';

// A firm name as it arrives (capitals kept), linked to its page unless its identity is not diffusible.
export function FirmName({ siren, name, className }: { siren: string; name: string; className?: string }) {
  if (!hasFirmPage(siren, name)) return <span className={className}>{name}</span>;
  return (
    <a href={href.firm(siren)} className={className ? `firm-link ${className}` : 'firm-link'}>
      {name}
    </a>
  );
}
