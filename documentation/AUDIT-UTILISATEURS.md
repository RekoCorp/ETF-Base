# Audit utilisateurs — 22/12/2026

Cinq profils d'investisseurs particuliers ont été **simulés** (ce ne sont pas de vraies personnes).
Chacun a suivi son parcours hebdomadaire sur le site réel, sur PC ou sur téléphone. Le but : trouver
ce qui les freine pour choisir un ETF, et le corriger sans rien rendre payant.

## Les cinq profils et leur usage chaque semaine

| Profil | Situation | Ce qu'il fait chaque semaine |
|---|---|---|
| **Léa**, 26 ans | Débutante, PEA, 150 €/mois, téléphone | « Quel ETF Monde je mets dans mon PEA ? » |
| **Marc**, 41 ans | Compte-titres, compare les frais, PC | Compare les ETF S&P 500 et vérifie qu'il a toujours le moins cher |
| **Hélène**, 63 ans | Retraitée prudente, obligations, or, monétaire | Vérifie que ses ETF sont toujours solides et lit l'aide sur chaque colonne |
| **Yanis**, 33 ans | Thématiques (semi-conducteurs, uranium, cuivre) | Veut savoir ce qui est **nouveau** depuis la semaine dernière |
| **Karim**, 29 ans | Courtier en ligne (XTB, Trade Republic) | Récupère l'ISIN et le ticker, garde sa sélection, l'exporte dans un tableur |

## Ce qui les a gênés, et ce qui a été fait

| # | Constat | Qui | Correction |
|---|---|---|---|
| 1 | Rien sur le site n'indique quel ETF est le meilleur de sa catégorie | Léa | Badge **🏆 CTO / 🏆 PEA** sur les gagnants, et lien « Les meilleurs par catégorie » |
| 2 | Chercher « S&P 500 » renvoyait un ETF Stoxx Europe 600 : la recherche lisait un champ invisible | Marc | La recherche porte sur nom, ISIN, ticker, émetteur et catégorie, et exige **tous** les mots tapés |
| 3 | Un ETF PEA sur l'Europe était affiché « Physique (présumé) » alors qu'il est synthétique | Marc, Léa | Royaume-Uni et Suisse pèsent environ 35 % de l'indice : un ETF PEA sur MSCI Europe ou Stoxx 600 est synthétique |
| 4 | Les en-têtes « Réplication », « Change », « Encours » ne s'expliquent pas | Hélène, Léa | Aide au survol (appui long sur téléphone) sur chaque colonne |
| 5 | Impossible de voir ce qui a changé depuis la semaine dernière | Yanis | Flux **RSS « Nouveautés »** (nouveaux ETF et changements de gagnants) et encadré « Ce qui a changé ces 7 derniers jours » dans la liste |
| 6 | Il faut refaire ses filtres à chaque visite | Karim, Marc | Les filtres et le tri sont gardés dans l'adresse : un favori rouvre la même vue ; bouton « Copier le lien de cette vue » |
| 7 | Pas d'export pour suivre dans un tableur | Karim | Bouton **« Télécharger (CSV) »** des lignes affichées, lisible par Excel et Google Sheets |

## Ce qui reste, faute de source gratuite fiable

- **Frais manquants** pour environ 50 ETF découverts automatiquement (ex. Vanguard S&P 500) : Yahoo
  ne les fournit pas. Affichés « — », jamais inventés.
- **1 200 ETF cachés** faute d'encours connu (règle « inconnu = caché », qui protège le seuil de 100 M€).
- **Éligibilité PEA** des ETF découverts : reconnue seulement quand le mot « PEA » figure dans le nom.

Ces trois limites viennent toutes du manque d'une source de données gratuite et fiable. justETF
les comblerait, mais n'a pas d'API officielle : son branchement reste une décision du propriétaire du projet.

## Ce qui n'a volontairement pas été fait

Les éléments retirés à la demande du propriétaire ne reviennent pas : colonnes Sélection,
Performance, Volatilité, Distribution, Émetteur ; menus Trier par et Zone ; cases à cocher. Les
gagnants sont signalés par un badge dans la colonne ETF, sans ajouter de colonne.
