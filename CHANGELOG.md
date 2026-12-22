# Historique

## 1.1.0 — 22/12/2026 : la liste sur GitHub

- `LISTE.md` et la page d'accueil du dépôt affichent le meilleur ETF de chaque catégorie (compte-titres
  et PEA) avec encours, frais, réplication, devise, historique, performance et pire baisse sur 5 ans.
  Régénérée par le robot à chaque passage ; ⚠️ signale moins de 3 ans d'historique.
- Fiabilité : les cotations américaines (jumeaux de même ticker) ne sont plus jamais utilisées pour un
  ETF UCITS, et les chiffres déjà enregistrés depuis ces cotations sont ignorés.
- Classement corrigé : « ex China » sort d'Actions Chine, « JPY » (devise de la part) ne classe plus en
  Yen, « Aerospace » ne classe plus en Spatial ; une règle corrigée s'applique dès le passage suivant.

## 1.0.0 — 21/12/2026 : projet validé

- Découverte automatique quotidienne : ESMA FIRDS, Xetra, SIX, Euronext, fusionnés par ISIN.
- Critères permanents : ETF/ETC UCITS domiciliés en Europe, capitalisants, achetables en France,
  encours ≥ 100 M€, sans crypto, ETN ni levier.
- Sélection automatique du meilleur ETF par catégorie (compte-titres et PEA) :
  le plus diversifié, puis le plus gros fonds.
- Site : tableau unique compact (PC et mobile), colonnes ★, ETF, Fiches, Catégorie, Encours (€),
  Devise, PEA, Réplication, Change, Frais ; application installable, lisible hors ligne.
- Publication du robot à l'épreuve des conflits : si main bouge pendant un passage, il repart de la
  dernière version, y remet ses données et réessaie (jusqu'à 5 fois).
- Encours vérifié dans la base prioritaire sur Yahoo (correction du VanEck Semiconductor).

## 0.1.0 — 20/12/2026 : première version

- Base de départ de ~110 ETF, corrigée : voir [CORRECTIONS.md](CORRECTIONS.md).
