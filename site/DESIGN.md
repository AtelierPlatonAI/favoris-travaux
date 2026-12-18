# Direction visuelle

Décidée par le coordinateur. Le worker du site l'exécute, il ne la remplace pas.

## Le sujet

Marchés publics de travaux en France. Lecteurs : dirigeants et chargés d'études de PME du BTP, acheteurs publics,
et les gens qui arrivent depuis LinkedIn. Travail unique de la page : pour un appel d'offres près de chez moi, voir qui
sont les 5 favoris, et pouvoir y croire parce que le site montre ses propres erreurs.

## L'idée : le panneau de chantier

Devant chaque chantier public il y a un panneau : maître d'ouvrage en haut, puis une ligne par lot avec l'entreprise
retenue (« LOT 01 GROS ŒUVRE ..... ENTREPRISE X »). Le site écrit ce panneau avant l'attribution.
Chaque appel d'offres est donc un panneau : bandeau sombre avec le maître d'ouvrage et la date limite, intitulé, puis
le tableau des lots. Dans la colonne « entreprise », les favoris sont passés au surligneur jaune, l'outil du chargé
d'études sur un dossier. La longueur du trait de surligneur encode la probabilité.

C'est l'élément dont on doit se souvenir. Tout le reste est sobre.

Ce qu'on évite exprès : fond crème avec serif et accent terracotta, fond noir avec un accent fluo, mise en page
« journal » à filets fins. Pas de dégradés, pas de verre dépoli, pas d'ombres floues, pas d'émojis, pas d'icônes décoratives.

## Couleurs

Deux couleurs franches : le jaune de la signalisation temporaire et le bleu des plans. Le reste est du papier et de l'encre.
(Première version en gris béton et noir asphalte : jugée trop terne le 2026-12-18.)

| Nom | Hex | Rôle |
|---|---|---|
| papier | `#FAF8F2` | fond de page |
| panneau | `#FFFFFF` | surface des panneaux et encadrés |
| jaune chantier | `#FFC800` | en-tête (texte encre dessus, comme un panneau de déviation), surligneur des favoris, sélection, « trouvé » ; jamais en couleur de texte sur fond clair |
| bleu plan | `#1D43A6` | grands titres, bandeaux des panneaux, traits forts, liens |
| encre | `#131D3B` | texte courant, texte sur jaune, infobulles |
| ardoise | `#56627E` | texte secondaire |
| trait | `#C3D2EC` | filets, bordures, ombre décalée |
| rubalise | `#D8301F` | seulement une date limite à moins de 3 jours |

Carte : échelle séquentielle en bleus, du clair au foncé, 5 classes (`--carte-1` à `--carte-5` dans `base.css`) :
`#C5D7F5`, `#94B2EA`, `#6288DA`, `#3A5FC2`, `#162F7A` ; département sans appel d'offres : blanc.
Numéros en encre sur les 3 classes claires, en blanc sur les 2 foncées.
Département survolé ou sélectionné : jaune chantier avec contour bleu. Le jaune n'apparaît nulle part ailleurs sur la carte.

Pavage de la vérification : jaune (trouvé), bleu moyen `--carte-3` (gagnant hors des 5 favoris), blanc cerné (gagnant absent de la liste).

Contraste AA partout. Texte encre sur jaune : oui. Texte blanc sur bleu plan : oui. Texte jaune sur clair : jamais.

## Typographie

Polices auto-hébergées avec `@fontsource` (aucun appel à un service tiers).

- **Titrage : Big Shoulders Display**, graisses 700 à 900, capitales, interlettrage serré. C'est le lettrage des panneaux.
  À utiliser avec retenue et seulement sur des chaînes courtes : titre de page, nom de département, numéros de lot,
  noms d'entreprises dans les panneaux, grands chiffres. Jamais sur un intitulé de marché (trop long).
- **Texte : IBM Plex Sans**, 400 et 600. Intitulés, paragraphes, libellés.
- **Données : IBM Plex Mono**, 400 et 500, chiffres tabulaires. Dates, pourcentages, SIREN, codes.

Échelle : titre d'accueil très grand (clamp vers 72 px sur bureau), noms d'entreprises 22 à 26 px, texte 16 px,
libellés de panneau en petites capitales Plex Sans 600 à 11 ou 12 px avec interlettrage large (« MAÎTRE D'OUVRAGE »,
« DATE LIMITE », « LOT »). Vérifier les capitales accentuées (É, È, Ç, Œ) dans la police de titrage.

## Formes

Rectangles nets, rayon 3 px au plus. Un panneau a un bandeau bleu en haut et une bordure bleue de 2 px.
Pas d'ombre floue ; si besoin de relief, un décalage dur de 3 px couleur trait. Grille de 8 px. Largeur de contenu 1200 px au plus.

## Écrans

Routes en hash (GitHub Pages) : `#/`, `#/dept/59`, `#/ao/26-122107`, `#/verification`, `#/methode`. `base: './'` dans Vite.

### Accueil
```
FAVORIS TRAVAUX                              Carte  Vérification  Méthode
---------------------------------------------------------------------------
QUI EST FAVORI POUR CHAQUE          |
APPEL D'OFFRES DE TRAVAUX ?         |          carte de France
sous-titre                          |          bleus
1 379 appels d'offres ouverts ..    |          numéros des départements
[ encadré honnêteté 37 % / 20 % ]   |          encart Île-de-France, encarts DOM
[ recherche ]                       |          légende
---------------------------------------------------------------------------
NORD : 42 APPELS D'OFFRES OUVERTS                       tri : date limite
[ panneau ] [ panneau ] ..
```
- La carte est le héros. SVG des départements, embarqué dans le site, sans tuiles ni clé d'API. Corse = un seul
  département de code "20". Encart agrandi pour Paris et la petite couronne (75, 92, 93, 94), encarts pour
  971, 972, 973, 974, 976. Numéro du département affiché dans chaque forme quand la place le permet.
  Survol : nom et nombre d'appels d'offres. Clic : la liste du département s'affiche sous la carte et l'URL change.
  Navigable au clavier ; une liste des départements triée par nombre double la carte (indispensable sur mobile).
- L'encadré honnêteté est un petit panneau, pas un bandeau marketing.
- La recherche filtre tous les appels d'offres de France (fichier `tenders.json`).

### Panneau d'un appel d'offres
```
+-----------------------------------------------------------------------+
| MAÎTRE D'OUVRAGE  VILLE DE BOUGUENAIS           DATE LIMITE  29 JANV. |   bandeau bleu, texte blanc
+-----------------------------------------------------------------------+
| Remplacement de la toiture par un bac acier du groupe scolaire ..     |   Plex Sans
| Procédure adaptée · Couverture · Publié le 17 déc. · Avis BOAMP ->    |
+--------+-------------------------+------------------------------------+
| LOT 01 | Couverture bac acier    | SOPREMA ENTREPRISES ====== 21 %    |   1er favori, surligné
|        |                         | + 4 autres favoris                 |
+--------+-------------------------+------------------------------------+
```
- Replié : le premier favori de chaque lot. Déplié : les 5, chacun avec son trait de surligneur proportionnel à `p`
  (échelle linéaire commune à toute la page, plafonnée), son pourcentage en Plex Mono, ses raisons en une ligne de
  texte ardoise, et un exemple de marché déjà gagné.
- La confiance du lot (« Chance que le gagnant soit parmi ces 5 ») se lit en bas du lot.
- Un avis à 20 lots doit rester lisible : lots repliés par défaut au-delà de 3, avec « Voir les 17 autres lots ».
- `#/ao/<id>` montre le même panneau seul, entièrement déplié, partageable.

### Vérification
- Grand chiffre en titrage (le taux de top 5), les trois chiffres secondaires à côté, en Plex Mono.
- Un pavage : un carré par appel d'offres (2 129), rangés par date d'attribution. Trouvé (rang 1 à 5) : jaune plein.
  Manqué mais dans la liste : bleu moyen plein. Gagnant absent de la liste : carré vide à bordure trait.
  Le remplissage ou non double la couleur, pour les daltoniens.
- Clic ou touche Entrée sur un carré : le cas s'ouvre en panneau à côté (en dessous sur mobile) avec nos 5 favoris et
  le vrai gagnant, surligné s'il est dans la liste.
- Filtres Tous / Trouvés / Manqués. Seul moment animé du site : à l'arrivée, les carrés se remplissent en une vague
  courte et le chiffre compte jusqu'à sa valeur. Rien si `prefers-reduced-motion`.

### Méthode
Texte de `COPY.md`, en une colonne étroite, avec les chiffres en Plex Mono. Aucune illustration.

## Mobile

Tout doit marcher à 360 px de large. La carte reste visible mais la liste des départements devient l'entrée principale.
Dans un panneau, le tableau des lots passe en blocs empilés. Cibles tactiles de 44 px.

## Finition

- Focus clavier visible (contour bleu de 2 px, décalé), balises sémantiques, `lang="fr"`.
- Dates en français (« 29 janv. 2027 »), pourcentages arrondis à l'unité, espace insécable avant « % » et « : ».
- Titre, description, image de partage `og.png` 1200 x 630 dans le style du panneau (le lien sera partagé sur LinkedIn),
  favicon : un mini panneau jaune et bleu.
- États vides et erreurs de chargement écrits, dans le ton de `COPY.md`.
- Si `meta.json` contient `"sample": true`, un bandeau rubalise « DONNÉES D'EXEMPLE » reste affiché en haut de chaque page.
