import { NotFoundError } from '../lib/data';

const WHAT: Record<string, string> = {
  meta: 'Les chiffres du site',
  index: "La liste des appels d'offres",
  dept: "Les appels d'offres de ce département",
  scoreboard: 'Les cas de vérification',
};

// Written error, never a blank page.
export function LoadError({ what, error, compact }: { what: keyof typeof WHAT; error?: unknown; compact?: boolean }) {
  const missing = error instanceof NotFoundError;
  return (
    <div className={compact ? 'load-error compact' : 'wrap load-error'} role="alert">
      <p className="load-error-title">
        {WHAT[what]} {missing ? "n'ont pas été trouvés sur le serveur." : "n'ont pas pu être chargés."}
      </p>
      <p>
        {missing
          ? 'Le calcul de cette nuit est peut-être encore en cours. Revenez dans quelques minutes.'
          : 'Vérifiez votre connexion, puis rechargez la page.'}
      </p>
    </div>
  );
}

export function Loading({ label }: { label: string }) {
  return (
    <p className="loading" role="status">
      {label}
    </p>
  );
}
