# ETF Base RekoCorp

**Site : https://rekocorp.github.io/ETF-Base/** · Dépôt : https://github.com/RekoCorp/ETF-Base

Base d'ETF **curée à la main** et **enrichie automatiquement** depuis des sources gratuites,
pour choisir le meilleur ETF de chaque catégorie avec toutes les données sous les yeux.

## Principe

| Fichier | Qui l'écrit | Contenu |
|---|---|---|
| `data/etfs.csv` | **Toi** | La sélection : ISIN, catégorie, PEA, TER, statut, commentaire |
| `data/metrics.csv` | Le robot | Cotations, perf 1/3/5 ans, volatilité, drawdown, corrélation au marché mondial, volume, cycle de vie |
| `data/candidates.csv` | Le robot | Nouveaux ETF repérés sur Xetra, à trier par toi |
| `docs/` | Le robot | Le tableau web filtrable (GitHub Pages) |
| `config/lada.yml` | Toi (par amendement) | Règles de LA LADA : rôles, cibles et bornes, bandes de rebalancement, critères de support |
| `config/portfolio.yml` | Toi, chaque trimestre | Tes positions réelles : tableau de bord, corrélation, redondance |

Le robot ne modifie jamais ta base. Il tourne tout seul chez GitHub (aucun serveur nécessaire) :
- **chaque jour** (05:47 UTC, sauf le lundi) : il relit la liste Xetra, ajoute les **nouveaux ETF** avec
  leurs données et retire ceux qui ne sont plus cotés, puis republie le site ;
- **chaque lundi** (05:17 UTC) et à chaque changement de la base : **mise à jour complète** des cours,
  performances et encours de tous les ETF, puis nouvelle sélection.
Chaque version reste dans l'historique git : un retour arrière est toujours possible.

## Critères permanents (filtre d'entrée)

Avant d'entrer dans la liste, chaque ETF passe par `config/criteres.yml` : uniquement ce qui est
fixé à sa création et ne change pas avec le temps.

| Critère | Choix (20/12/2026) |
|---|---|
| Structure et domicile | Fonds UCITS + ETC adossés à du physique ; fonds US et ETP crypto exclus |
| Réplication | Physique exigée pour l'or et les obligations d'État ; swap accepté pour les actions |
| Distribution | Parts capitalisantes uniquement |
| Couverture de change | Parts couvertes et non couvertes, signalées dans la colonne « Change » |
| Type | ETF et ETC uniquement : aucune crypto, aucun ETN ; toutes devises |
| Achetable en France | Part ouverte aux particuliers (code CFI du registre ESMA), cotée en France ou sur une plateforme européenne ou suisse |
| Encours | 100 M€ minimum, réexaminé à chaque passage : un ETF plus petit (ou d'encours inconnu) réapparaît dès qu'il passe le seuil |

La distribution (capitalisant/distribuant) vient en priorité du **code CFI officiel** publié par l'ESMA
(norme ISO 10962), puis de ta base, puis du nom de la part.

## Le meilleur de chaque catégorie (`config/selection.yml`)

1. Le plus **diversifié** : un ETF régional doit couvrir tous les secteurs ; un ETF sectoriel ou
   thématique doit couvrir le plus de régions (monde > zone > pays).
2. Puis le **plus gros fonds** (encours converti en euros).
3. Un gagnant **compte-titres** et un gagnant **PEA** quand un ETF éligible existe, plus deux remplaçants.

Les exclus restent consultables sur le site (« Voir les exclus »), avec la raison.

## Sources (toutes gratuites, fusionnées par ISIN : jamais de doublon)

- **ESMA FIRDS** (régulateur européen, officiel) : chaque semaine, la liste de TOUS les ETF admis à la
  négociation dans l'UE, toutes bourses confondues (Xetra, Paris, Amsterdam, Milan, Madrid…), avec leurs
  places de cotation. C'est elle qui fait apparaître les ETF cotés seulement à Paris (PEA).
- **Xetra** (Deutsche Börse) : liste quotidienne avec les codes de cotation.
- **SIX Swiss Exchange** : liste publique des ETF cotés en Suisse (hors du registre européen).
- **Euronext** : tentée à chaque passage, ignorée tant que son export reste vide.

Tri gratuit avant tout appel : catégorie, exclusions (levier, crypto, ETN), parts distribuantes,
une seule part par fonds. Les survivants sont ensuite enrichis via Yahoo dans la limite d'un budget
(250 par jour, 600 le lundi) : les nouveaux d'abord, puis les plus anciens. Le tableau se remplit
donc en quelques jours, puis reste à jour en continu.


- **OpenFIGI** (Bloomberg, officiel) : ISIN → cotations. Preuve qu'un ETF existe toujours.
- **Deutsche Börse Xetra**, fichier public « All tradable instruments » : recensement quotidien
  des 2 300+ ETF cotés à Francfort. Sert à confirmer les cotations et à découvrir les nouveaux.
- **Yahoo Finance via yfinance** (non officiel) : historique de cours. Les indicateurs sont
  calculés par le projet à partir des clôtures, pas recopiés.

Ce qui reste **manuel** faute de source gratuite fiable : éligibilité PEA, TER, catégorie,
commentaire. La validation vérifie quand même la cohérence (ex. : PEA impossible hors EEE ou pour un ETC).

## Cycle de vie d'un ETF

`active` → absent d'OpenFIGI **et** de Xetra 3 lundis de suite → signalé `introuvable` dans la PR
→ tu vérifies chez l'émetteur → tu passes `status` à `closed`. Statuts : `active`, `watch`,
`closed`, `not_eu_retail` (fonds US sans DIC PRIIPs, non achetables par un particulier UE).

## Démarrage

```bash
pip install -r requirements.txt
python -m etfbase.validate     # contrôle qualité (bloque la CI si erreur)
python -m pytest -q
python -m etfbase.update       # métriques (réseau requis)
python -m etfbase.discover     # candidats Xetra
python -m etfbase.site         # génère docs/
```

Sur GitHub :
1. *Settings → Pages* : source `main`, dossier `/docs`.
2. *Settings → Actions → General* : cocher « Allow GitHub Actions to create and approve pull requests ».
3. Optionnel : créer une clé gratuite sur openfigi.com et l'ajouter en secret `OPENFIGI_API_KEY`.
4. *Actions → Mise à jour hebdomadaire → Run workflow* pour le premier lancement.

## Ajouter un ETF

Copier une ligne de `data/candidates.csv` (ou en écrire une) dans `data/etfs.csv`, compléter
catégorie, PEA, TER, commentaire. `python -m etfbase.validate` doit afficher 0 erreur.

> Ceci est un outil d'information personnel, pas un conseil en investissement.

## Sur PC et sur mobile

Le site est un tableau unique (en-tête et nom de l'ETF figés, défilement horizontal au doigt sur téléphone), avec 14 filtres, le tri sur chaque colonne et, pour chaque ETF, un lien vers la fiche de l'émetteur et vers justETF. Il s'installe comme une application :
- **Android / Chrome / Edge (PC)** : bouton « Installer l'application » en haut de la page.
- **iPhone (Safari)** : bouton Partager → « Sur l'écran d'accueil ».

La dernière version consultée reste lisible hors ligne.
