# Favoris travaux

Pour chaque appel d'offres de travaux ouvert au BOAMP, le site donne les 5 entreprises les mieux placées, d'après
l'historique public des marchés attribués.

Site : https://atelierplatonai.github.io/favoris-travaux/

## Ce que ça vaut

Sur 2 129 appels d'offres de 2026 que le modèle n'avait jamais vus, le gagnant est parmi les 5 favoris dans 35 % des
cas. En regardant seulement qui a déjà travaillé pour l'acheteur, c'est 19 %. Pour chacun de ces cas, le modèle n'a eu
que les données publiques au moment où l'avis est paru.

Un favori n'est pas un gagnant : dans près de deux cas sur trois, c'est une autre entreprise qui l'emporte.

## Comment ça marche

- Deux sources publiques : les avis du BOAMP, et les données essentielles de la commande publique (617 000 marchés de
  travaux attribués depuis 2018).
- Pour chaque lot, on dresse une liste d'environ 260 entreprises candidates : celles qui ont déjà travaillé pour
  l'acheteur, les plus actives du département dans ce métier, celles qui ont gagné des marchés aux intitulés proches.
- Un modèle de classement (LightGBM LambdaRank) les ordonne. Il a appris sur les marchés de 2024 et 2025, et il a été
  testé sur ceux de 2026.
- Chaque nuit, une tâche GitHub Actions récupère les avis ouverts, recalcule les favoris et republie le site. Chaque
  semaine, une autre ajoute les nouveaux marchés attribués. Quand seul le code du site change, une troisième le
  republie en une minute avec les derniers favoris calculés.
- Pas de base de données : le site lit des fichiers JSON.

## Organisation

- `pipeline/` : lecture des avis, historique, moteur de classement, calcul de chaque nuit
- `models/` : le modèle, sa calibration, ses résultats, les 2 129 cas de vérification
- `site/` : le site (Vite, React, TypeScript)
- `research/` : les scripts de l'étude d'origine
- `CONTRACT.md` : format des données et conventions du code

Les fichiers lourds (historique, embeddings des intitulés) sont dans la release `data` du dépôt.

## Lancer en local

```sh
pip install -r requirements.txt
gh release download data --dir data
python -m pipeline.live --data-dir data --out site/public/data
cd site && npm ci && npm run dev
```

Fait par Thomas Bourgeois, [atelier-platon.ai](https://atelier-platon.ai).
