# Direction visuelle

Décidée par le coordinateur. Le worker du site l'exécute, il ne la remplace pas.

Version 3, du 2026-12-18. Les deux premières ont été refusées : « panneau de chantier » en gris et noir (« trop gris
et noire »), puis la même en jaune et bleu saturés (« c'est une cata, pourquoi c'est aussi moche »). Ce qui n'allait
pas : capitales très condensées en titres, bordures épaisses, ombres dures décalées, bandeaux de couleur vive sur
toute la largeur, surligneur jaune qui coupait les noms d'entreprise au milieu d'un mot. Rien de cela ne revient.

## Le sujet

Marchés publics de travaux en France. Lecteurs : dirigeants et chargés d'études de PME du BTP, acheteurs publics,
et les gens qui arrivent depuis LinkedIn. Travail unique de la page : pour un appel d'offres près de chez moi, voir qui
sont les 5 favoris, et pouvoir y croire parce que le site montre ses propres erreurs.

## L'idée : un outil de l'atelier

Le site est une démonstration d'atelier-platon.ai. Il reprend donc son identité, telle quelle : papier, encre, bleu de
plan, Bricolage Grotesque. Quelqu'un qui passe du site à atelier-platon.ai doit avoir l'impression de rester dans la
même maison. Référence à lire avant d'écrire une ligne : `/home/user/Projects/atelier-platon/src/app/globals.css`,
ses composants `Planche.tsx` et `Hero.tsx`, et le site en ligne https://atelier-platon.ai.

Dans cette identité, le bleu est une matière, pas une couleur d'interface : c'est le bleu des plans. Tout ce qui est un
**dessin** est posé sur une **planche** bleue, avec un cadre fin, des cotes et un cartouche. Ici il y a deux dessins :
la carte de France et le pavage de la vérification. Tout le reste (textes, listes, appels d'offres) est sur papier,
calme, avec des filets fins.

L'élément dont on doit se souvenir : la carte de France dessinée comme une planche de bureau d'études, traits blancs
sur bleu, avec sa nomenclature (la liste des départements) et son cartouche. Tout le reste est sobre.

## Couleurs

Les mêmes jetons qu'atelier-platon.ai, sans en ajouter.

| Nom | Hex | Rôle |
|---|---|---|
| papier | `#EEEDE9` | fond de page |
| feuille | `#FBFBF9` | fiches d'appel d'offres, champs, encadrés |
| encre | `#15171A` | texte, boutons |
| encre douce | `#5B5E66` | texte secondaire, libellés |
| ligne | `#D3D1CA` | filets de 1 px, bordures |
| bleu | `#10428E` | fond des planches, barres de probabilité, liens au survol |
| bleu profond | `#0B3070` | texte sur bleu pâle |
| bleu pâle | `#D9E3F6` | piste des barres, pastilles, libellés sur planche |
| jaune | `#F4C20D` | un accent rare : soulignement d'un mot ou d'un chiffre clé, département ou carré sélectionné, date limite à moins de 3 jours, sélection de texte |

Pas de rouge. Pas de dégradé. Le jaune ne sert jamais de couleur de texte et jamais de grand aplat.

Sur une planche : texte blanc, libellés en bleu pâle, traits en blanc à 32 % d'opacité.

Carte (sur la planche) : du bleu vers le blanc, plus il y a d'appels d'offres plus c'est clair. Aucun appel d'offres :
pas de remplissage, seulement le contour. Puis 5 classes, à ajuster à l'œil autour de
`#2C5AA6`, `#5681C4`, `#8CACDE`, `#C5D6F1`, `#FFFFFF`. Limites entre départements : trait fin de la couleur de la planche.
Numéros : blancs sur les classes foncées, bleu profond sur les claires. Survol et sélection : jaune, numéro en encre.

Contraste AA partout.

## Typographie

Deux familles, auto-hébergées avec `@fontsource-variable` (aucun appel à un service tiers) :

- **Bricolage Grotesque** variable, avec les axes `opsz` et `wdth` : titres, interface, texte, chiffres.
- **Newsreader** italique : la « voix », ce que quelqu'un d'autre a écrit. Ici : l'exemple de marché déjà gagné cité
  sous un favori (« Déjà gagné : « .. » »). Nulle part ailleurs.

Les anciennes polices (Big Shoulders Display, IBM Plex Sans, IBM Plex Mono) sont retirées du projet.

Échelle, reprise d'atelier-platon.ai :
- titre d'accueil et titres de page : `clamp(2.6rem, 5.5vw, 5rem)`, interligne 1, interlettrage -0.024em, graisse 700,
  **en bas de casse** (jamais de capitales), `text-wrap: balance` ;
- titre de section (« Nord : 56 appels d'offres ouverts ») : `clamp(2rem, 3.6vw, 3.1rem)`, 1.05, -0.02em, graisse 650 ;
- sous-titre, chapeau : `clamp(1.25rem, 1.7vw, 1.5rem)` ;
- texte : 1rem à 1.0625rem, interligne 1.5 à 1.6 ;
- **cote** (le lettrage de dessin, pour tous les libellés : « MAÎTRE D'OUVRAGE », « DATE LIMITE », « LOT 01 »,
  légendes, cartouche) : 0.75 à 0.8125rem, graisse 600, `font-stretch: 75%`, interlettrage 0.1em, capitales.
- chiffres alignés en colonne : `font-variant-numeric: tabular-nums`. Plus de police à chasse fixe.

Les noms d'entreprise arrivent en capitales dans les données : on les affiche tels quels, en Bricolage 600, à taille
de texte (1rem à 1.125rem). Jamais en très grand.

## Formes

Rayon 3 px. Filets de 1 px couleur ligne. Aucune ombre, sauf éventuellement une ombre douce sous une infobulle.
Beaucoup d'air : marges de section généreuses, comme sur atelier-platon.ai. Largeur de contenu 1240 px au plus.
Boutons : fond encre, texte blanc, graisse 600 ; au survol fond bleu. Liens : soulignement fin, flèche « → » qui avance
au survol (`.link-arrow` du site de référence). Transitions de 0.18 s.

## Composants

### La planche
Bloc bleu, marge intérieure de 10 px, puis un cadre de 1 px en blanc à 32 %. Dedans : le dessin, ses cotes et légendes
en lettrage de cote, et en bas un **cartouche** : une rangée de cases séparées par des traits fins, chacune avec un
libellé en cote (bleu pâle) et une valeur (blanc, graisse 500). Voir `.planche`, `.planche-frame`, `.cartouche` dans le
site de référence.

### La fiche d'appel d'offres
```
+--------------------------------------------------------------------------+
| MAÎTRE D'OUVRAGE                                            DATE LIMITE  |   libellés en cote, encre douce
| Mairie d'Oyonnax                                   21 déc. 2026, 16 h 00 |   graisse 650
|--------------------------------------------------------------------------|   filet 1 px
| Déploiement des contrôles d'accès sur la commune d'Oyonnax               |   intitulé, graisse 600, 1.25rem
| Procédure adaptée ouverte · Contrôle d'accès · Publié le 26 nov. 2026    |   encre douce
| Voir l'avis au BOAMP →                                                   |
|--------------------------------------------------------------------------|
| LOT 01   Contrôles d'accès   | 1  DESENFUMAGE SYSTEME ..        13 %     |
|                              |    [====------------------------]         |   barre bleue sur piste bleu pâle
|                              |    + 4 autres favoris                     |
+--------------------------------------------------------------------------+
```
- Fond feuille, bordure 1 px ligne, rayon 3 px, pas d'ombre.
- Un favori : son rang (cote), son nom entier et lisible, son pourcentage à droite (graisse 650, chiffres tabulaires),
  et dessous une **barre** fine (6 à 8 px) dont la longueur donne la probabilité : bleu sur piste bleu pâle, même
  échelle linéaire pour toute la page, plafonnée. La barre ne passe jamais derrière le texte.
- Déplié : les 5 favoris, chacun avec ses raisons en une ligne d'encre douce, et l'exemple de marché déjà gagné en
  Newsreader italique.
- La confiance du lot (« Chance que le gagnant soit parmi ces 5 ») en bas du lot, en encre douce, le chiffre en encre.
- Date limite à moins de 3 jours : pastille jaune, texte encre. Avis clos : encre douce.
- Un avis à 20 lots doit rester lisible : lots repliés par défaut au-delà de 3, avec « Voir les 17 autres lots ».
- `#/ao/<id>` montre la même fiche seule, entièrement dépliée, partageable.

### Ce que ça vaut
Le bloc de chiffres d'atelier-platon.ai (« 40 % des TPE-PME .. ») : un chiffre en gras, sa phrase, une barre bleue sur
piste bleu pâle. Deux lignes : nos 5 favoris (35 %), la règle du sortant (19 %), sur la même échelle. Puis la source en
petit et le lien vers la vérification.

## Écrans

Routes en hash (GitHub Pages) : `#/`, `#/dept/59`, `#/ao/26-122107`, `#/verification`, `#/methode`. `base: './'` dans Vite.

### En-tête et pied
En-tête sur papier, sans bandeau : à gauche un petit signe et « Favoris travaux » (graisse 650), à droite Carte,
Vérification, Méthode, puis un petit bouton encre « atelier-platon.ai » qui ouvre https://atelier-platon.ai.
Page courante : soulignement jaune de 2 px. Pied : filet, texte en encre douce, « Un outil atelier-platon.ai ».

### Accueil
```
Favoris travaux                         Carte  Vérification  Méthode  [atelier-platon.ai]

Qui est favori pour chaque                      chapeau (2 phrases)
appel d'offres de travaux ?                     35 %  ============----------
(« favori » souligné en jaune)                  19 %  ======----------------
                                                Voir la vérification →
+----------------------------------- planche -------------------------------------+
| NOMENCLATURE                         |                                          |
| 75  Paris                65  ====    |            carte de France               |
| 59  Nord                 56  ===     |            traits blancs sur bleu        |
| ..  (12 lignes)                      |            encart Paris, encarts DOM     |
| Voir les 100 départements            |            légende en cote               |
|---------------------------------------------------------------------------------|
| DESSIN  Appels d'offres ouverts | AVIS  1 558 | LOTS  5 804 | RELEVÉ  18 déc. | SOURCE BOAMP |
+---------------------------------------------------------------------------------+
[ recherche ]
Nord : 56 appels d'offres ouverts                              tri : date limite | publication
[ fiche ] [ fiche ] ..
```
- La planche prend toute la largeur. La liste des départements (triée par nombre d'avis, avec une petite barre) est la
  nomenclature du dessin : elle est dans la planche, à gauche de la carte sur bureau, sous la carte sur mobile.
- La carte : SVG des départements, embarqué, sans tuiles ni clé d'API. Corse = un seul département de code "20".
  Encart agrandi pour Paris et la petite couronne (75, 92, 93, 94), encarts pour 971, 972, 973, 974, 976, chacun dans un
  cadre fin avec son titre en cote. Numéro du département dans chaque forme quand la place le permet.
  Survol : nom et nombre d'appels d'offres. Clic : la liste du département s'affiche sous la planche et l'URL change.
  Navigable au clavier, comme aujourd'hui.
- La recherche (champ sur feuille, grand, sous la planche) filtre tous les appels d'offres de France (`tenders.json`).

### Vérification
- Titre « On vérifie », chapeau, puis le grand chiffre (35 %) en Bricolage 700, souligné en jaune, sa phrase, et les
  trois chiffres secondaires à côté, chacun avec son libellé.
- Le pavage est le deuxième dessin : il est sur une planche. Un carré par appel d'offres (2 129), rangés par date
  d'attribution. Trouvé (rang 1 à 5) : carré blanc plein. Gagnant hors des 5 favoris : carré plein d'un bleu moyen.
  Gagnant absent de la liste : carré vide, contour fin. Carré sélectionné : jaune. Légende en cote dans la planche,
  cartouche en bas (cas, trouvés, hors des 5, absents, période).
- Clic ou touche Entrée sur un carré : le cas s'ouvre dans une fiche à côté (dessous sur mobile) avec nos 5 favoris et
  le vrai gagnant ; s'il est dans la liste, sa ligne porte une pastille jaune « gagnant ».
- Filtres Tous / Trouvés / Manqués en contrôle segmenté (actif : fond encre, texte blanc).
- Seul moment animé du site : à l'arrivée, les carrés apparaissent en une vague courte et le chiffre compte jusqu'à sa
  valeur. Rien si `prefers-reduced-motion`.

### Méthode
Texte de `COPY.md`, en une colonne étroite, titres de section en graisse 650 sans capitales, filets fins.
« Qui a fait ça » se termine par un bouton encre vers atelier-platon.ai. Aucune illustration.

## Mobile

Tout doit marcher à 360 px de large. Sur la planche d'accueil : la carte d'abord, puis la nomenclature, qui est l'entrée
principale au doigt ; le cartouche passe sur 2 colonnes. Dans une fiche, le tableau des lots passe en blocs empilés.
Cibles tactiles de 44 px. Menu : les trois liens restent visibles, le bouton atelier-platon.ai passe dans le pied.

## Finition

- Focus clavier visible : contour bleu de 2 px décalé de 3 px ; jaune sur une planche.
- Balises sémantiques, `lang="fr"`, tout ce qui est accessible aujourd'hui le reste (carte au clavier, `aria-live`).
- Dates en français (« 29 janv. 2027 »), pourcentages arrondis à l'unité, espace insécable avant « % » et « : ».
- Image de partage `og.png` 1200 x 630 : fond papier, le titre en Bricolage avec « favori » souligné en jaune, et à
  droite un morceau de planche (la carte) ou une fiche avec ses barres. Favicon : un petit carré bleu de plan, cadre fin
  blanc, un trait jaune. `theme-color` : papier.
- États vides et erreurs de chargement écrits, dans le ton de `COPY.md`.
- Si `meta.json` contient `"sample": true`, un bandeau jaune, texte encre en cote, « DONNÉES D'EXEMPLE », reste affiché
  en haut de chaque page.
- Jamais de tiret cadratin ni demi-cadratin dans un texte affiché.
