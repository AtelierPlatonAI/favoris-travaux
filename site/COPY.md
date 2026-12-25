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
- Légende des carrés : Chaque carré est un appel d'offres. En blanc : le gagnant était dans les 5 favoris. Cliquez pour voir le détail.
- Détail d'un cas : Nos 5 favoris / Le gagnant / Trouvé, en position {rank} / Gagnant hors des 5 favoris (position {rank}) / Gagnant absent de notre liste
- Filtres : Tous / Trouvés / Manqués

## Méthode

### D'où viennent les données
Deux sources publiques. Les avis d'appel d'offres viennent du BOAMP. Les marchés attribués viennent des données essentielles de la commande publique, publiées par le ministère de l'Économie : {contracts} marchés de travaux depuis 2018, {firms} entreprises.

### Comment ça marche
Pour chaque appel d'offres, on dresse d'abord une liste d'environ 260 entreprises candidates : celles qui ont déjà travaillé pour l'acheteur, les plus actives du département dans ce métier, et celles qui ont gagné des marchés aux intitulés proches. Un modèle les classe ensuite. Il a appris sur les marchés de 2024 et 2025, puis il a été testé sur ceux de 2026.

### Ce que ça vaut
Sur {test_queries} appels d'offres de 2026, le gagnant est dans les 5 favoris dans {top5} % des cas. Le premier favori gagne dans {top1} % des cas. Un favori n'est pas un gagnant : dans près de deux cas sur trois, c'est une autre entreprise qui l'emporte.

### Pages entreprise
Pour chaque entreprise, on cherche les lots ouverts qui ressemblent aux marchés qu'elle a déjà gagnés, dans ses départements et ceux d'à côté. « Son métier » mesure cette ressemblance, d'après l'intitulé et le type de travaux. Ce n'est pas une chance de gagner. « Si elle répond » part du nombre d'offres attendu sur le lot : si on en attend 5, c'est environ 1 chance sur 5, comme si toutes se valaient. L'ordre de la liste tient aussi compte de la distance et des acheteurs qu'elle connaît.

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

## Recherche d'entreprise (`#/entreprises`)

- Navigation : Entreprises
- Titre : Où votre entreprise est-elle bien placée ?
- Sous-titre : Cherchez une entreprise parmi les {firms} qui ont gagné un marché public de travaux depuis 2018. Pour chacune : les lots ouverts dans son métier, et ses principaux concurrents.
- Champ : Nom de l'entreprise ou SIREN
- Résultat : {name} · {département} · {wins} marchés · {match} lots ouverts dans son métier (si match > 0)
- Nombre de résultats : {n} entreprises / Aucune entreprise trouvée. Le site ne connaît que celles qui ont déjà gagné un marché public de travaux.
- Liste : Premières favorites aujourd'hui / {top1} lots où elle est en tête
- Chargement : Chargement de la liste des entreprises.

## Page d'une entreprise (`#/entreprise/<siren>`)

- Libellé : Entreprise · SIREN {siren} · {département principal}
- Chapeau : {wins} marchés publics de travaux gagnés depuis 2018, dont {wins_24m} ces deux dernières années.
  - si total > 0 : {total} lots ouverts autour de ses départements correspondent à son métier. (1 : 1 lot ouvert autour de ses départements correspond à son métier.)
  - sinon : Aucun lot ouvert autour de ses départements ne correspond à son métier.
- Planche : légende Marchés gagnés par département / cartouche Dessin, Marchés, Départements, Premier, Dernier, Source (DECP)
- Nomenclature : + {n} autres départements

### Les lots ouverts dans son métier
- Sous-titre : {total} lots ouverts autour de ses départements ressemblent aux marchés qu'elle gagne. En premier, ceux qui sont aussi les plus proches de ses habitudes.
  - si total dépasse le nombre de lots écrits, entre les deux phrases : Voici les {n} premiers.
  - 1 lot : 1 lot ouvert autour de ses départements ressemble aux marchés qu'elle gagne.
- Chiffre de droite : Son métier / {trade} %
- Repères (une ligne chacun, dans cet ordre) :
  - Si elle répond : environ 1 chance sur {N} / {N} offres attendues en moyenne (N = nombre d'offres attendu, arrondi ; si N = 1 : seule offre attendue)
  - Secteur : {dept_wins} marchés gagnés dans le département (sinon : Nouveau département pour elle, le plus proche où elle a gagné : {nom} ({code}))
  - Acheteur (si buyer_wins > 0) : {buyer_wins} marchés gagnés chez cet acheteur, le dernier en {buyer_last_year} (1 marché : 1 marché gagné chez cet acheteur, en {buyer_last_year})
  - Déjà gagné : « {title} » ({year}). Un titre coupé par le pipeline (160 caractères) finit par « … » après le dernier mot entier.
- Repli : Voir les {n} autres / Replier
- Note sous la liste : « Son métier » dit à quel point le lot ressemble aux marchés qu'elle a gagnés, ce n'est pas une chance de gagner. « Si elle répond » est une moyenne : 1 divisé par le nombre d'offres attendu.
- Vide : Aucun lot ouvert autour de ses départements ne ressemble assez aux marchés qu'elle gagne. La liste change chaque nuit.
- Lot clos depuis le dernier calcul : affiché en fin de liste, avec sa date.

### Ses principaux concurrents
- Sous-titre : Les entreprises qui gagnent sur le même terrain qu'elle depuis 3 ans : chez les mêmes acheteurs, dans les mêmes métiers et les mêmes départements.
- Carte : Concurrent {i} / Terrain commun : {strength} %
- Lignes :
  - {shared_buyers} acheteurs en commun, dont {buyer 1} et {buyer 2} (1 acheteur en commun : {buyer 1})
  - Même métier : {label} dans le département {dept name} ({dept})
  - Devant elle sur {ahead_open} lots ouverts (si > 0)
- Exemple : Dernier marché gagné chez un acheteur commun : « {title} » ({year})
- Vide : Pas assez de marchés ces 3 dernières années pour lui trouver des concurrents.

### Son historique
- Titres : Marchés par année / Métiers / Acheteurs fidèles / Groupements
- Année en cours : en cours
- Acheteur : {wins} marchés, le dernier le {last}
- Groupement : {together} marchés ensemble
- Montant médian : Montant médian de ses marchés : {amount_median} €
- Vide groupements : Aucun marché en groupement.

### Fin de page
- Encadré : Ce que le site sait d'elle : les marchés publics de travaux qu'elle a gagnés depuis 2018, quand l'acheteur les a déclarés. Ni ses offres perdues, ni ses prix.
- Appel : Avec vos propres données (offres perdues, prix, plan de charge), je peux construire pour vous un outil qui signale chaque matin les appels d'offres où vous êtes bien placé.
- Bouton : atelier-platon.ai

### Cas particuliers
- Non diffusible, titre : Entreprise non diffusible
- Non diffusible, phrase : Cette entreprise a demandé que son identité ne soit pas diffusée. Le site montre seulement ses marchés.
- Nom inconnu : SIREN {siren}
- SIREN inconnu : Aucune entreprise avec ce SIREN dans notre historique. Le site ne connaît que les entreprises qui ont déjà gagné un marché public de travaux depuis 2018. / lien : Chercher une entreprise
- Acheteur sans nom : Acheteur public (SIREN {siren})
- Département inconnu (aucun marché avec un département dans les données) : Les données ne précisent pas le département de ses marchés.
- Liste vide dans l'historique : Aucun
- Intitulé manquant : Appel d'offres sans intitulé
