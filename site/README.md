# Site Favoris travaux

Site statique Vite + React + TypeScript. Il lit les fichiers JSON de `public/data/` (format dans `../CONTRACT.md`,
section « JSON read by the site ») et ne fait aucune requête vers un autre domaine : polices auto-hébergées
(`@fontsource`), carte embarquée, aucun suivi d'audience, aucun cookie.

## Commandes

```sh
npm install
npm run sample     # données d'exemple dans public/data/ (meta.json contient "sample": true)
npm run dev        # serveur de développement
npm run build      # vérification des types puis construction dans dist/
npm run preview    # sert dist/
```

`public/data/` n'est pas versionné : le pipeline le régénère chaque nuit.

Le site fonctionne depuis un sous-dossier (`base: './'`, routes en hash : `#/`, `#/dept/59`, `#/ao/<id>`,
`#/verification`, `#/methode`). Pour que l'image de partage ait une adresse absolue (LinkedIn l'exige), construire
avec `SITE_URL=https://<org>.github.io/favoris-travaux/ npm run build`.

Outils de développement :

- `npm run og` : régénère `public/og.png` (1200 x 630) et les icônes PNG.
- `npm run map -- <departements-version-simplifiee.geojson> <departements-avec-outre-mer.geojson>` :
  régénère `src/map/france.json`.
- `npm run shots -- <url du site> <dossier>` : captures des 5 écrans en 1440 px et 390 px, et liste des requêtes
  sorties du domaine (Playwright).

## Fond de carte

Contours des départements : [france-geojson](https://github.com/gregoiredavid/france-geojson) de Grégoire David,
tracés issus d'IGN Admin Express (édition 2018), sous
[Licence Ouverte / Open Licence d'Etalab](https://www.etalab.gouv.fr/licence-ouverte-open-licence).
Fichiers utilisés : `departements-version-simplifiee.geojson` (métropole) et `departements-avec-outre-mer.geojson`
(départements d'outre-mer, simplifiés par `scripts/build-map.mjs`). La Corse (2A et 2B) est fusionnée en un seul
département de code `20`. Le résultat projeté (Lambert conique, encart Paris et petite couronne, encarts 971 à 976)
est versionné dans `src/map/france.json` ; le site ne télécharge rien.

Polices : Big Shoulders Display, IBM Plex Sans et IBM Plex Mono, sous licence SIL Open Font License 1.1.
