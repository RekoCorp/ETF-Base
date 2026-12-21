# ETF Base RekoCorp

[![Mise à jour automatique](https://github.com/RekoCorp/ETF-Base/actions/workflows/update.yml/badge.svg)](https://github.com/RekoCorp/ETF-Base/actions/workflows/update.yml)
[![CI](https://github.com/RekoCorp/ETF-Base/actions/workflows/ci.yml/badge.svg)](https://github.com/RekoCorp/ETF-Base/actions/workflows/ci.yml)

**👉 Le site : https://rekocorp.github.io/ETF-Base/**

Un tableau unique, filtrable sur PC et sur téléphone, des ETF qu'un **investisseur particulier
français, long terme** peut réellement acheter. Le tableau se met à jour **tout seul, chaque jour** :
un robot scanne les registres officiels européens, ajoute les nouveaux ETF qui passent les critères,
et désigne le meilleur de chaque catégorie, pour le compte-titres et pour le PEA.

> Outil d'information. Ce n'est pas un conseil en investissement : vérifie toujours le DIC
> (document d'informations clés) de l'émetteur avant d'acheter.

---

## Ce que fait le site

| Colonne | Contenu |
|---|---|
| ★ | Mettre une ligne de côté : elle reste en haut du tableau (mémorisé sur ton appareil) |
| ETF | Nom, ISIN, ticker ; badge « Nouveau » si découvert dans les 30 derniers jours |
| Fiches | Lien vers la fiche de l'émetteur et vers justETF |
| Catégorie | Actions Monde, Or, Semi-conducteurs, Énergie fossile… |
| Encours (€) | Taille du fonds (actifs gérés), convertie en euros ; source au survol |
| Devise | Devise de la part (EUR, USD…) |
| PEA | Éligible au PEA |
| Réplication | Physique ou synthétique (swap) |
| Change | Part couverte ou non contre le risque de change |
| Frais % | Frais courants annuels (TER) |

Filtres : recherche libre, catégorie, devise, PEA, et sous « Plus de filtres » : émetteur, type
(ETF/ETC), frais maximum. Tri d'un clic sur chaque en-tête. Sous le titre : date de la dernière
mise à jour, nombre d'ETF ajoutés sur le dernier mois, et les critères de filtrage appliqués.

Le site s'installe comme une application (bouton « Installer » sur Android/Chrome/Edge ;
Partager → « Sur l'écran d'accueil » sur iPhone) et reste lisible hors ligne.

## Critères permanents (`config/criteres.yml`)

Un ETF n'apparaît que s'il remplit **tous** ces critères. Ils portent sur ce qui est fixé à la
création du fonds et ne change pas avec le temps.

| Critère | Règle |
|---|---|
| Type | ETF ou ETC uniquement : aucune crypto, aucun ETN, aucun levier ni vente à découvert |
| Structure | Fonds UCITS domicilié en Europe, ou ETC adossé à du physique. Fonds US et hors Europe exclus |
| Réplication | Physique exigée pour l'or et les obligations d'État ; swap accepté pour les actions |
| Distribution | Parts **capitalisantes** confirmées uniquement (les ETC le sont par nature) |
| Change | Parts couvertes et non couvertes acceptées, signalées dans la colonne « Change » |
| Achetable en France | Part ouverte aux particuliers (code CFI officiel) et cotée en France ou sur une plateforme européenne ou suisse |
| Encours | **100 M€ minimum**, revérifié à chaque passage : un ETF plus petit, ou dont l'encours est inconnu, apparaît dès qu'il passe le seuil. Aucune liste noire |
| Devise | Indifférente (colonne et filtre pour choisir) |

## Le meilleur de chaque catégorie (`config/selection.yml`)

1. Le plus **diversifié** : un ETF régional doit couvrir tous les secteurs ; un ETF sectoriel doit
   couvrir le plus de régions possible (monde > zone > pays).
2. À diversification égale, le **plus gros fonds** (encours en euros), puis les frais les plus bas.
3. Un gagnant pour le **compte-titres** et un pour le **PEA** quand un ETF éligible existe.

## Comment ça marche

```
             ┌──────────── GitHub Actions (aucun serveur à toi) ────────────┐
ESMA FIRDS ──┤                                                              │
Xetra ───────┤  discover : fusion par ISIN (zéro doublon), tri gratuit      │
SIX Suisse ──┤      │                                                       │
Euronext ────┤      ▼                                                       │
             │  Yahoo / OpenFIGI : cours, encours, frais (budget d'appels)  │
             │      ▼                                                       │
             │  criteria : critères permanents + encours ≥ 100 M€           │
             │      ▼                                                       │
             │  select : meilleur CTO / PEA par catégorie                   │
             │      ▼                                                       │
             │  site : génère docs/ → publié sur GitHub Pages               │
             └──────────────────────────────────────────────────────────────┘
```

**Calendrier** (`.github/workflows/update.yml`) :
- **chaque jour** vers 05:47 UTC (sauf lundi) : recherche des nouveaux ETF, 250 enrichissements Yahoo ;
- **chaque lundi** vers 05:17 UTC : mise à jour complète des cours et encours, 600 enrichissements ;
- **à chaque modification** de `data/etfs.csv`, `config/` ou `etfbase/` : relance immédiate.

GitHub peut décaler les tâches planifiées de quelques heures aux heures chargées ; c'est normal.
Chaque publication est un commit `data: …` : tout l'historique est consultable et réversible.

### Sources (gratuites, fusionnées par ISIN)

| Source | Apporte |
|---|---|
| **ESMA FIRDS** (registre officiel UE, hebdomadaire) | Tous les ETF admis dans l'UE, code CFI (capitalisant/distribuant, ouvert aux particuliers), devise, places de cotation |
| **Deutsche Börse Xetra** (quotidien) | ETF cotés à Francfort et leurs codes |
| **SIX Swiss Exchange** | ETF cotés en Suisse |
| **Euronext** | Tentée à chaque passage ; ignorée tant que son export public reste vide (Paris est déjà couvert par FIRDS) |
| **OpenFIGI** (Bloomberg) | ISIN → cotations, preuve qu'un ETF existe toujours |
| **Yahoo Finance** (via `yfinance`, non officiel) | Cours, encours, frais, nom complet |

**Limite connue :** Yahoo ne connaît pas l'encours de tous les ETF européens, et se trompe parfois
(il confond certains fonds UCITS avec leur équivalent américain). D'où deux garde-fous : un ETF dont
l'encours est inconnu reste caché, et un encours vérifié et daté dans `data/etfs.csv`
(`aum_manual_eur`, `aum_manual_date`) passe toujours avant Yahoo.

## Structure du dépôt

```
config/          Les règles, modifiables sans toucher au code
  criteres.yml     critères permanents
  selection.yml    règle du « meilleur » et niveaux de diversification
  categories.yml   mots-clés de classement (A+B = tous requis, !MOT = exclusion)
  issuers.yml      liens vers les fiches émetteurs
  settings.yml     budgets d'appels, sources
data/            Données
  etfs.csv         ta base curée (seul fichier écrit à la main)
  candidates.csv   ETF découverts automatiquement (robot)
  metrics.csv      cours et indicateurs (robot)
  selection.csv    gagnants par catégorie (robot)
docs/            Le site publié (généré, ne pas éditer)
etfbase/         Le code Python (sources/, criteria, select, site, template.html…)
reports/         Comptes rendus de chaque passage du robot
tests/           Tests automatiques (pytest)
```

## Lancer en local

```bash
pip install -r requirements.txt
python -m pytest -q            # tests
python -m etfbase.validate     # contrôle qualité de data/etfs.csv
python -m etfbase.discover     # découverte (réseau requis)
python -m etfbase.select       # sélection des meilleurs
python -m etfbase.site         # génère docs/ ; ouvrir docs/index.html via un serveur local
```

Configuration GitHub (déjà faite) : *Settings → Pages* sur `main` / `docs`, Actions autorisées à
écrire. Optionnel : clé gratuite openfigi.com en secret `OPENFIGI_API_KEY`.

Pour ajouter un ETF à la main, corriger un encours ou changer une règle : voir
[CONTRIBUTING.md](CONTRIBUTING.md). Historique des changements : [CHANGELOG.md](CHANGELOG.md).
