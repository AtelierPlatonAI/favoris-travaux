#!/usr/bin/env bash
# Download public works contracts (DECP) from data.economie.gouv.fr, both formats.
set -euo pipefail
OUT="$(cd "$(dirname "$0")/.." && pwd)/data"
API="https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets"
WHERE='codecpv like "45*" or ccag="Travaux"'

# New format (2022 decree): mostly 2024 to 2026
curl -sS --compressed --fail -G "$API/decp-2022-marches-valides/exports/csv" \
  --data-urlencode "where=$WHERE" \
  --data-urlencode "select=id,nature,objet,codecpv,procedure,titulaire_id_1,titulaire_typeidentifiant_1,titulaire_id_2,titulaire_id_3,acheteur_id,dureemois,datenotification,datepublicationdonnees,montant,formeprix,offresrecues,ccag,idaccordcadre,lieuexecution_code,lieuexecution_typecode,techniques,idmodification,source" \
  --data-urlencode "delimiter=;" -o "$OUT/decp2022_works.csv"

# Old format (2019 decree): 2018 to 2023
curl -sS --compressed --fail -G "$API/decp-v3-marches-valides/exports/csv" \
  --data-urlencode "where=$WHERE" \
  --data-urlencode "select=id,nature,objet,codecpv,procedure,titulaire_id_1,titulaire_typeidentifiant_1,titulaire_id_2,titulaire_id_3,acheteur_id,dureemois,datenotification,datepublicationdonnees,montant,formeprix,offresrecues,ccag,idaccordcadre,lieuexecution_code,lieuexecution_typecode,technique,booleanmodification,source" \
  --data-urlencode "delimiter=;" -o "$OUT/decpv3_works.csv"

wc -l "$OUT"/*.csv
ls -lh "$OUT"
