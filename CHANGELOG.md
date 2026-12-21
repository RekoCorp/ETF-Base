# Historique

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
