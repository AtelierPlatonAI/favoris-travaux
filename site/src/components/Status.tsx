import { NotFoundError } from '../lib/data';

const WHAT: Record<string, string> = {
  meta: 'Les chiffres du site',
  index: "La liste des appels d'offres",
  dept: "Les appels d'offres de ce département",
  scoreboard: 'Les cas de vérification',
  firms: 'Les noms des entreprises',
  firm: "Les chiffres de l'entreprise",
};

// Written error, never a blank page.
export function LoadError({ what, error, compact }: { what: keyof typeof WHAT; error?: unknown; compact?: boolean }) {
  const missing = error instanceof NotFoundError;
  const body = (
    <>
      <p className="note-title">
        {WHAT[what]} {missing ? "n'ont pas été trouvés sur le serveur." : "n'ont pas pu être chargés."}
      </p>
      <p>
        {missing
          ? 'Le calcul de cette nuit est peut-être encore en cours. Revenez dans quelques minutes.'
          : 'Vérifiez votre connexion, puis rechargez la page.'}
      </p>
    </>
  );
  if (compact)
    return (
      <div className="note load-error" role="alert">
        {body}
      </div>
    );
  return (
    <div className="wrap" role="alert">
      <div className="note load-error page">{body}</div>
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
