# Faire évoluer ETF Base

Toute modification poussée sur `main` relance le robot : le site est à jour quelques minutes après.
Avant de pousser : `python -m pytest -q` et `python -m etfbase.validate` doivent afficher 0 erreur
(la CI le vérifie aussi).

## Ajouter un ETF à la main

La découverte est automatique, mais tu peux forcer un ETF dans `data/etfs.csv` : une ligne avec au
minimum `isin`, `name`, `category`, `asset_type` (ETF ou ETC), `pea` (oui/non), `ter`, `status`
(`active`). Il devra quand même passer les critères permanents pour apparaître.

## Corriger un encours faux ou manquant

Si Yahoo ne donne pas l'encours (ETF caché) ou en donne un faux, relève le chiffre sur le site de
l'émetteur et renseigne dans `data/etfs.csv` :

- `aum_manual_eur` : l'encours en euros (ex. `683000000`) ;
- `aum_manual_date` : la date du chiffre (`AAAA-MM-JJ`).

Ce chiffre passe avant Yahoo. Mets-le à jour de temps en temps : il n'évolue pas tout seul.

## Changer une règle

- Critères d'entrée : `config/criteres.yml` (ex. `encours_min_eur`).
- Règle du meilleur, mots « monde / zone / pays » : `config/selection.yml`.
- Classement en catégories : `config/categories.yml`. Les catégories sont testées dans l'ordre ;
  `A+B` exige tous les mots, `!MOT` exclut la catégorie.

## Signaler une erreur

Ouvre une *issue* avec le modèle « Erreur sur un ETF » : ISIN, ce qui est faux, et le lien de la
source qui le prouve.

## Code

Python 3.12. Chaque source est un module de `etfbase/sources/` qui doit échouer proprement
(message clair, jamais de plantage du passage complet). Toute règle nouvelle s'accompagne d'un test
dans `tests/`.
