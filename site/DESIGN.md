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

## Pages entreprise (ajout du 2026-12-21)

Même identité, mêmes jetons, mêmes composants. Rien de nouveau dans la palette. Le site se retourne : au lieu de
« qui est favori pour cet appel d'offres », la page répond à « quels lots ouverts sont dans le métier de cette entreprise, et contre qui ».
Lecteur type : le dirigeant d'une PME qui arrive de LinkedIn et tape le nom de sa boîte.

### Navigation
En-tête : Carte, Entreprises, Vérification, Méthode. Sur mobile, les quatre liens restent visibles (taille de cote,
espacement réduit), le bouton atelier-platon.ai reste dans le pied. Partout où un nom d'entreprise s'affiche (favoris
d'une fiche, cas de la vérification, concurrents, « devant »), il devient un lien vers sa page : couleur encre, pas de
soulignement au repos, soulignement fin et couleur bleu au survol. Une entreprise non diffusible n'a pas de lien.

### `#/entreprises` : la recherche
```
Où votre entreprise est-elle                    chapeau (2 phrases)
bien placée ?   (« bien placée » souligné jaune)
[ Nom de l'entreprise ou SIREN                                   ]   champ feuille, grand, comme l'accueil
résultats (20 au plus) : NOM  ·  département  ·  2 412 marchés  ·  37 lots ouverts dans son métier  →
PREMIÈRES FAVORITES AUJOURD'HUI (cote)
table de 12 lignes : rang, nom, département, nombre de lots où elle est première, petite barre bleue
```
- `firms.json` se charge à l'arrivée sur la page (pas avant), l'état de chargement est écrit.
- Recherche côté client : texte normalisé (accents retirés, capitales, ponctuation en espaces) ; chaque mot tapé doit
  commencer un mot du nom ; ou bien des chiffres qui commencent un SIREN (espaces ignorés). Tri par marchés gagnés.
  `aria-live` sur le nombre de résultats. Entrée ouvre le premier résultat.

### `#/entreprise/<siren>` : la page d'une entreprise
```
ENTREPRISE · SIREN 329 338 883 · RHÔNE (69)                                 cote, encre douce
COLAS FRANCE                                                                 h1, voir ci-dessous
chapeau : « 2 412 marchés publics de travaux gagnés depuis 2018, dont 610 ces deux dernières années.
37 lots ouverts aujourd'hui correspondent à son métier. »  (« 37 » souligné jaune)

+----------------------------------- planche -------------------------------------+
| NOMENCLATURE                          |                                          |
| 69  Rhône             312  ====       |     carte de France de SES marchés       |
| 59  Nord              120  ==         |     (même dessin que l'accueil)          |
| .. (10 lignes, puis « + 54 autres »)  |                                          |
|---------------------------------------------------------------------------------|
| DESSIN Marchés gagnés par département | MARCHÉS 2 412 | DÉPARTEMENTS 64 | PREMIER 2018 | DERNIER 30 nov. 2026 |
+---------------------------------------------------------------------------------+

Les lots ouverts dans son métier                                             titre de section
37 lots ouverts autour de ses départements ressemblent aux marchés qu'elle gagne. Voici les 15 premiers. ..
[ fiche lot ] x 5, puis « Voir les 10 autres »
note : ce que disent les deux chiffres

Ses principaux concurrents                                                   titre de section
phrase d'explication
[ carte ] [ carte ]      grille de 2 colonnes, 1 sur mobile, 6 cartes au plus
[ carte ] [ carte ]

Son historique                                                               titre de section
MARCHÉS PAR ANNÉE : 9 barres verticales fines (2018 à l'année en cours), valeur au-dessus, année en cote dessous
MÉTIERS | ACHETEURS FIDÈLES | GROUPEMENTS    trois colonnes (une sur mobile), petites tables à filets
Montant médian de ses marchés : 85 000 €

encadré feuille : ce que le site sait d'elle (limites) + bouton encre atelier-platon.ai
```
- **Titre** : ici, et seulement ici, le nom de l'entreprise est le titre de la page. Il arrive en capitales : on le
  garde tel quel, Bricolage 650, `clamp(1.9rem, 3.4vw, 2.75rem)`, interligne 1.05, interlettrage 0.005em,
  `text-wrap: balance`. Pas la taille du titre d'accueil : des capitales en 5rem ont déjà été refusées.
- **La planche** est le dessin de la page, et l'élément dont on se souvient : l'empreinte de l'entreprise sur la carte
  de France. Même composant et même géométrie que l'accueil. Remplissage par nombre de marchés gagnés, 5 classes de
  la rampe de l'accueil (plus il y a de marchés, plus c'est clair), aucun marché : contour seul. Survol : nom et
  nombre de marchés ; pas de clic. La nomenclature (10 premiers départements, petite barre) est la version lisible
  au clavier et au lecteur d'écran.
- **Fiche lot** (feuille, filet 1 px, rayon 3 px ; version du 2026-12-25, remplace la fiche chance et sa barre segmentée) :
  ```
  | NORD (59) · LOT 02 · DATE LIMITE 12 JANV.                         SON MÉTIER |  cote ; date à moins de 3 jours : pastille jaune
  | Remplacement de la toiture du groupe scolaire  (lien vers #/ao/<id>)   88 %  |  graisse 600 ; pourcentage graisse 650, 1.75rem
  | Couverture bac acier · VILLE DE X                                  [======-] |  encre douce ; barre pleine à 100 %
  |------------------------------------------------------------------------------|
  | Si elle répond   environ 1 chance sur 5   5 offres attendues en moyenne       |  1.25rem graisse 650, puis encre douce
  | Secteur          11 marchés gagnés dans le département                        |  encre douce
  | Acheteur         7 marchés gagnés chez cet acheteur, le dernier en 2024       |  seulement si elle y a gagné
  | Déjà gagné       « Réfection de la couverture de l'école » (2025)             |  Newsreader italique
  ```
  Deux chiffres, dans cet ordre : « Son métier » (ressemblance, à droite, avec sa barre) et « Si elle répond » (première
  ligne des repères, plus grande que les autres). Ils ne se mélangent jamais : pas de pourcentage sur le deuxième, pas
  de barre. Libellés des repères en graisse 600 dans une colonne de 8.5rem. L'ordre des fiches est celui du fichier,
  jamais un tri par « Son métier » ; un lot clos passe en fin de liste. Un point de séparation ne reste jamais seul en
  bout de ligne. Sous la liste, la note de `COPY.md` en encre douce.
- **Carte de concurrent** (feuille, filet 1 px) : « CONCURRENT 1 » en cote, le nom (lien, graisse 600), à droite
  « Terrain commun » en cote et le pourcentage, dessous une barre fine (même composant, échelle : le plus fort
  concurrent de la page = barre pleine). Puis 2 à 3 lignes d'encre douce (acheteurs communs, métiers communs,
  « devant elle sur 3 lots ouverts ») et l'exemple en Newsreader italique. Hauteurs égales dans une rangée.
- **Années** : barres bleu sur papier, largeur 18 à 28 px, coins de 2 px en haut, l'année en cours en bleu pâle avec
  « en cours » en cote. **Tables** : comme la nomenclature, nombre à droite en chiffres tabulaires ; métiers avec une
  petite barre de part.
- Entreprise non diffusible : titre « Entreprise non diffusible », la phrase de COPY.md sous le chapeau, le reste
  identique. SIREN inconnu : page d'erreur écrite, lien vers la recherche.
- Animation : aucune, sauf l'apparition de la barre de la fiche lot (0.4 s, une fois), rien si
  `prefers-reduced-motion`.
- Mobile 360 px : la carte puis la nomenclature, fiche lot en une colonne (« Son métier » et sa barre sous le titre,
  libellé des repères au-dessus de leur valeur), cartes de concurrents empilées, années défilables à l'horizontale si
  besoin.
