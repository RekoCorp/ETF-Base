# Historique

## 2.0.1 — 24/12/2026 : documentation finale

- README : schéma de fonctionnement à jour (liste unique `pool.py`, mise à jour de la base),
  déclencheurs et budgets complets, frais en vert expliqués, section « Statut et licence ».
- CONTRIBUTING : format exact des colonnes de `data/etfs.csv` (`pea` vaut `true`/`false`, pas
  oui/non), durée de validité d'un encours saisi, règle du « ex » dans les catégories.
- Dernières mentions de l'ancienne méthode LA LADA retirées du code.

## 2.0.0 — 24/12/2026 : version finale, prête pour la durée

- **Une seule liste** : `pool.py` construit une fois les ETF retenus ; la sélection et le site en
  partent. Avant, deux constructions parallèles risquaient de diverger avec le temps (résultat
  vérifié identique : mêmes 321 ETF, mêmes 40 gagnants).
- **Code mort retiré** : méthode LA LADA (régime de marché, moyenne mobile 7 ans, rôles), portefeuille,
  corrélations, rendu des colonnes supprimées ; moins d'appels Yahoo à chaque passage.
- **Site plus léger** : `data.json` passe de 519 à 214 Ko (seuls les champs affichés).
- **Garde-fous dans le temps** : un encours saisi à la main n'est plus utilisé après 18 mois
  (avertissement dès 12 mois) ; `reports/a-verifier.md` liste ce qu'il faut revérifier.
- **Dépendances suivies** : Dependabot propose chaque mois les mises à jour (dont yfinance) ; la CI
  ajoute une analyse statique et reconstruit sélection et site sur les données du dépôt.
- **Fusion champ par champ** : quand Yahoo répond sans l'encours (il omet parfois ce champ), la
  valeur connue est gardée ; avant, 59 ETF découverts et 5 de la base avaient perdu leur encours au
  premier passage de la 2.0.0. Données restaurées, test ajouté.
- Bug corrigé avant publication : constante de bourses effacée par le nettoyage (l'analyse statique
  l'a trouvée), désormais couverte par un test.

## 1.4.1 — 24/12/2026 : la découverte enrichit à nouveau

- Faux « Yahoo bloqué » : Yahoo répondait (cours de 106 des 114 ETF de la base actualisés), mais la
  file d'attente de la découverte était remplie de 345 fonds hors d'Europe (US, CA, HK…), jamais
  affichables et sans cotation européenne ; 25 échecs d'affilée faisaient sauter le coupe-circuit.
  Ils sont écartés dès le tri gratuit, et « aucune cotation européenne connue » n'est plus compté
  comme une panne.

## 1.4.0 — 23/12/2026 : l'appli sur l'écran d'accueil

- Bouton **📲 Installer l'appli** à côté du titre, sur téléphone : installation native sur Android,
  geste expliqué sur iPhone ; il disparaît une fois l'appli installée.
- Raccourcis sur l'icône (appui long, Android) : ETF éligibles PEA, plus gros fonds, moins chers.

## 1.3.1 — 23/12/2026 : planification fiable

- GitHub a décalé de 8 h la mise à jour du lundi et sauté celle du mardi. Le robot a maintenant trois
  créneaux par jour (deux pour la complète du lundi) ; un créneau s'arrête tout de suite si le travail
  du jour est déjà publié, sans solliciter Yahoo deux fois.

## 1.3.0 — 22/12/2026 : audit utilisateurs

Cinq profils d'investisseurs simulés sur leur usage hebdomadaire
([rapport](documentation/AUDIT-UTILISATEURS.md)). Tout reste gratuit :

- 🏆 CTO / PEA sur le meilleur ETF de chaque catégorie, directement dans le tableau.
- Flux RSS des nouveautés (nouveaux ETF, changements de gagnants) et « Ce qui a changé ces 7 derniers
  jours » dans LISTE.md, à partir de l'historique quotidien des gagnants.
- Filtres et tri gardés dans l'adresse (favori, lien à partager) ; export CSV des lignes affichées.
- Aide au survol de chaque colonne.
- Recherche : tous les mots tapés, sur les champs visibles seulement (« S&P 500 » ne renvoie plus le
  Stoxx Europe 600).
- Réplication : un ETF PEA sur l'Europe (MSCI Europe, Stoxx 600) est synthétique, plus « physique ».

## 1.2.0 — 22/12/2026 : audit complet

- **PEA** : « EuroPEAn » ne rend plus un ETF éligible au PEA (le mot PEA est exigé) ; les fonds
  français au code CFI « mixte » sont jugés sur le nom officiel de leur part, ce qui fait réapparaître
  les ETF PEA de la base (BNP Paribas Easy S&P 500 devient le gagnant PEA Actions USA).
- **Classement** : un mot placé après « ex » ne classe jamais (« Commodity ex Agriculture » sort
  d'Agriculture) ; un ETF thématique sans zone dans son nom est présumé mondial (iShares Automation &
  Robotics 4,8 Md€ gagne en Robotique).
- **Doublons** : une même part écrite de deux façons (« S&P » / « SP », « Screened » / « Scrn »,
  part « S ») ne compte plus pour deux fonds.
- **Perte de données corrigée** : quand Yahoo ne répondait pas (limite d'appels), le robot effaçait
  les encours déjà connus ; 178 ETF avaient disparu. Désormais une réponse ratée ne remplace jamais
  une donnée valide, les appels sont espacés, un coupe-circuit s'arrête après 25 échecs d'affilée,
  et un passage lancé par une modification n'enrichit que 150 ETF. Données restaurées.
- **Vérifiés et saisis** : Amundi PEA S&P 500 Acc, BNP Paribas Easy S&P 500 EUR C, Amundi PEA MSCI
  Europe Acc, BNP Paribas Easy Stoxx Europe 600 EUR C (capitalisants, PEA) ; une obligation « ex-US »
  ne tombe plus en Actions Monde Ex USA.
- **Robot** : planification réenregistrée (04:53 et 04:23 UTC) ; le site signale en rouge des
  données de plus de 36 h ; `data.json` toujours revalidé par le navigateur.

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

- Base de départ de ~110 ETF, corrigée : voir [documentation/CORRECTIONS.md](documentation/CORRECTIONS.md).
