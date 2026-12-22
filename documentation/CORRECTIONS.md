# Corrections appliquées à la liste de départ (20/12/2026)

- **iShares US Property Yield (IUSP)** : ISIN `IE00B1FZSN43` invalide (clé de contrôle fausse),
  remplacé par `IE00B1FZSF77`. À confirmer sur la fiche iShares.
- **iShares € Ultrashort Bond (ERNX)** : devise USD → EUR (c'est un fonds en euros).
- **DBA, XSEA, FRDM, NOBL** : fonds domiciliés aux USA → statut `not_eu_retail`. Sans DIC PRIIPs,
  un particulier de l'UE ne peut en pratique pas les acheter. « UCITS » retiré du nom de XSEA et FRDM
  (un fonds US n'est pas UCITS).
- **Amundi MSCI AC Asia ex Japan (APX)** : le commentaire parlait de « frais nuls » alors que le TER est 0,50 %.
- **MSCI World** : poids des USA harmonisé (« près de 75 % » contredisait « près de 70 % » ailleurs).
- **MSCI Nordic** : concentration sur Novo Nordisk retirée (affirmation datée, à recalculer).
- **SPDR Global Real Estate** : fin du commentaire en anglais traduite.
- Coquille « Lég;rement » corrigée ; région « India » unifiée en « Inde ».
- Colonne `asset_type` ajoutée (ETF / ETC / ETF US) : les ETC (or, matières premières, yen) sont
  des titres de créance, avec un risque émetteur que n'a pas un ETF UCITS.
