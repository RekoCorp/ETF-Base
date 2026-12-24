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

Python 3.12. Avant de pousser : `python -m pyflakes etfbase tests`, `python -m etfbase.validate`
et `python -m pytest -q` (la CI fait les trois, puis reconstruit la sélection et le site).

Trois règles pour que le projet reste cohérent dans le temps :

1. **Une seule liste.** `etfbase/pool.py` construit les lignes une fois (critères, encours, une part
   par fonds). La sélection et le site partent de là ; ne recalcule jamais un filtre ailleurs.
2. **Une source qui échoue ne casse rien.** Chaque module de `etfbase/sources/` renvoie un message
   clair au lieu de planter, et une réponse vide ne remplace jamais une donnée connue.
3. **Les règles vivent dans `config/`**, pas dans le code ; toute règle nouvelle vient avec un test
   dans `tests/` et une ligne dans `CHANGELOG.md`.
