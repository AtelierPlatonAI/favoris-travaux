# Textes du site

Textes à reprendre tels quels (voix de Thomas : direct, simple, phrases courtes, sans emphase). Les valeurs entre
accolades viennent des fichiers JSON. Jamais de tiret cadratin ni demi-cadratin. Jamais « va gagner » : on dit « favori »,
« bien placé ».

## Nom et navigation

- Nom du site : Favoris travaux
- Navigation : Carte / Vérification / Méthode

## Accueil

- Titre : Qui est favori pour chaque appel d'offres de travaux ?
- Sous-titre : Pour chaque appel d'offres de travaux ouvert au BOAMP, voici les 5 entreprises les mieux placées, d'après {contracts} marchés déjà attribués.
- Ligne de chiffres : {open_tenders} appels d'offres ouverts, {open_lots} lots. Mis à jour le {date}.
- Encadré honnêteté : Le gagnant est parmi nos 5 favoris un peu plus d'une fois sur trois ({top5} %). En regardant seulement qui a déjà travaillé pour l'acheteur, c'est moins d'une fois sur cinq ({incumbent_top5} %).
- Lien de l'encadré : Voir la vérification
- Carte, légende : Appels d'offres ouverts par département
- Recherche : Chercher un acheteur, une ville, un mot de l'intitulé

## Liste d'un département

- Titre : {name} : {tenders} appels d'offres ouverts
- Tri : Date limite / Publication
- Vide : Aucun appel d'offres de travaux ouvert au BOAMP dans ce département aujourd'hui.

## Fiche d'un appel d'offres

- Libellés : Maître d'ouvrage / Date limite / Publié le / Procédure / Lot / Voir l'avis au BOAMP
- Repli des favoris : + {n} autres favoris / Replier
- Repli des lots : Voir les {n} autres lots
- Titre du bloc : Les 5 favoris
- Confiance : Chance que le gagnant soit parmi ces 5 : {confidence} %
- Raisons (n'afficher que celles qui ne sont pas nulles ni à zéro) :
  - {buyer_wins} marchés gagnés chez cet acheteur, le dernier en {buyer_last_year}
  - {dept_trade_wins} marchés de ce métier dans le département
  - {similar_wins} marchés aux intitulés proches dans le département
  - {total_wins} marchés gagnés au total
- Exemple de marché passé : Déjà gagné : « {title} » ({year})
- Mention même acheteur : chez cet acheteur
- Acheteur inconnu : Cet acheteur n'a aucun marché dans l'historique. Le classement s'appuie seulement sur le département, le métier et l'intitulé.
- Lot sans favori : Pas assez d'historique pour proposer des favoris.

## Vérification

- Titre : On vérifie
- Sous-titre : {n} appels d'offres de 2026 dont on connaît maintenant le gagnant. Le modèle ne les avait jamais vus.
- Grand chiffre : {top5} % / légende : le gagnant était parmi nos 5 favoris
- Chiffres secondaires : Premier favori gagnant : {top1} % / Gagnant dans les 10 premiers : {top10} % / En regardant seulement qui a déjà travaillé pour l'acheteur : {incumbent_top5} %
- Légende des carrés : Chaque carré est un appel d'offres. En couleur : le gagnant était dans les 5 favoris. Cliquez pour voir le détail.
- Détail d'un cas : Nos 5 favoris / Le gagnant / Trouvé, en position {rank} / Gagnant hors des 5 favoris (position {rank}) / Gagnant absent de notre liste
- Filtres : Tous / Trouvés / Manqués

## Méthode

### D'où viennent les données
Deux sources publiques. Les avis d'appel d'offres viennent du BOAMP. Les marchés attribués viennent des données essentielles de la commande publique, publiées par le ministère de l'Économie : {contracts} marchés de travaux depuis 2018, {firms} entreprises.

### Comment ça marche
Pour chaque appel d'offres, on dresse d'abord une liste d'environ 260 entreprises candidates : celles qui ont déjà travaillé pour l'acheteur, les plus actives du département dans ce métier, et celles qui ont gagné des marchés aux intitulés proches. Un modèle les classe ensuite. Il a appris sur les marchés de 2024 et 2025, puis il a été testé sur ceux de 2026.

### Ce que ça vaut
Sur {test_queries} appels d'offres de 2026, le gagnant est dans les 5 favoris dans {top5} % des cas. Le premier favori gagne dans {top1} % des cas. Un favori n'est pas un gagnant : dans près de deux cas sur trois, c'est une autre entreprise qui l'emporte.

### Les limites
- travaux uniquement
- seulement les appels d'offres publiés au BOAMP, qui ne les porte pas tous
- tous les acheteurs ne déclarent pas leurs marchés, donc il manque des victoires dans l'historique
- on ne sait jamais qui a perdu : seuls les gagnants sont publiés
- une entreprise qui n'a jamais gagné de marché public ne peut pas apparaître

### Qui a fait ça
Thomas Bourgeois, atelier-platon.ai. Je construis ce genre d'outil à la demande, branché sur vos données : vos anciennes offres, vos résultats, votre plan de charge. Il travaille jour et nuit et vous signale les appels d'offres où vous êtes bien placé.
- Lien : atelier-platon.ai (https://atelier-platon.ai)

## Pied de page

Données publiques : BOAMP et données essentielles de la commande publique. Un favori n'est pas un gagnant. Mis à jour chaque nuit.
