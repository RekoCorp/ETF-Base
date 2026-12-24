"""Filtre d'entrée : les critères PERMANENTS de config/criteres.yml.

Appliqué avant l'affichage et avant la sélection. Chaque ETF exclu garde la raison écrite,
consultable sur le site (« voir les exclus »), pour que le filtre reste vérifiable.
"""
import yaml
from . import CONFIG
from .dedupe import is_accumulating
from .isin import domicile


CRYPTO_WORDS = ("BITCOIN", " BTC", "ETHEREUM", " ETH ", "SOLANA", "CRYPTO", " XRP", "CARDANO", "POLKADOT",
                "AVALANCHE", "LITECOIN", "DOGECOIN", "CHAINLINK", "STAKING", "STAKED")


def load():
    return yaml.safe_load((CONFIG / "criteres.yml").read_text(encoding="utf-8"))


def is_physical_etc(name):
    up = (name or "").upper()
    return "PHYSICAL" in up or "PHYS." in up or " PHYS " in f" {up} "


def is_synthetic(name):
    up = (name or "").upper()
    return "SWAP" in up or "SYNTHETIC" in up


# Catégories qu'un ETF PEA peut détenir physiquement (≥ 75 % d'actions de l'Espace économique
# européen). « Actions Europe » n'en fait PAS partie : Royaume-Uni et Suisse pèsent ~35 % des
# indices MSCI Europe / Stoxx 600, donc un ETF PEA sur ces indices est forcément synthétique.
EUROPEAN = ("Actions France", "Actions Scandinavie", "Cash EUR")


def replication(row):
    """Synthétique si le nom le dit, ou si l'ETF est éligible au PEA sur un indice non européen
    (la loi impose alors un swap). Sinon physique, présumé : à confirmer sur la fiche émetteur."""
    manual = (row.get("replication_manual") or "").lower()
    if manual == "synthétique" or is_synthetic(row.get("name")):
        return "Synthétique (swap)"
    if manual == "physique":
        return "Physique"
    pea = row.get("pea") in (True, "true")
    if pea and row.get("category") not in EUROPEAN:
        return "Synthétique (PEA, présumé)"
    if row.get("asset_type") == "ETC" and is_physical_etc(row.get("name")):
        return "Physique"
    return "Physique (présumé)"


def hedging(name):
    up = (name or "").upper()
    if "HEDGED" not in up:
        return "Non couvert"
    for ccy in ("EUR", "USD", "GBP", "CHF"):
        if f"{ccy} HEDGED" in up or f"HEDGED {ccy}" in up or f"{ccy}-HEDGED" in up:
            return f"Couvert {ccy}"
    return "Couvert"


def is_pea_name(name):
    """Éligible PEA d'après le nom : le MOT « PEA » (« Amundi PEA S&P 500 », « … Swap PEA … »).
    Jamais les lettres P-E-A au milieu d'un mot : « EuroPEAn » n'est pas un ETF PEA."""
    import re
    return re.search(r"(?<![A-Z])PEA(?![A-Z])", (name or "").upper()) is not None


def distribution(row):
    """Part capitalisante ? Ordre de confiance : registre officiel ESMA FIRDS (code CFI),
    puis ta base (colonne distribution), puis le nom de la part."""
    from .sources.firds import cfi_distribution
    if row.get("asset_type") == "ETC":
        return True          # un ETC (or, métal) ne verse jamais de dividende : capitalisant par nature
    official = cfi_distribution(row.get("cfi"))
    if official == "capitalisant":
        return True
    if official == "distribuant":
        return False
    manual = (row.get("distribution_manual") or "").strip().lower()
    if manual in ("capitalisant", "acc"):
        return True
    if manual in ("distribuant", "dist"):
        return False
    # Code CFI « mixte » (J) ou absent : fréquent pour les fonds français (FCP/SICAV), dont le
    # prospectus autorise les deux. On lit alors le nom OFFICIEL de la part dans le registre ESMA
    # (« … UCITS ETF Acc », « … EUR C », « … Capitalisation »), puis le nom affiché.
    for name in (row.get("official_name"), row.get("name")):
        verdict = is_accumulating(name)
        if verdict is not None:
            return verdict
    return None


def distribution_source(row):
    from .sources.firds import cfi_distribution
    if row.get("asset_type") == "ETC":
        return "ETC : aucun dividende"
    if cfi_distribution(row.get("cfi")) in ("capitalisant", "distribuant"):
        return "registre ESMA (CFI)"
    if (row.get("distribution_manual") or "").strip():
        return "ta base"
    if is_accumulating(row.get("official_name")) is not None:
        return "nom officiel de la part (registre ESMA)"
    return "nom de la part"


def buyable_in_france(row):
    """Achetable par un particulier en France : part non réservée aux professionnels (code CFI) et
    cotée en France ou admise sur une plateforme de l'Union européenne ou de Suisse
    (registre ESMA FIRDS, Xetra, SIX). None = places inconnues : on ne conclut pas."""
    from .sources.firds import cfi_professional_only
    if cfi_professional_only(row.get("cfi")):
        return False
    venues = row.get("venues") or ""
    if not venues:
        return None
    return True


def physical_required(category, crit):
    """Vrai si la catégorie fait partie des « briques » où la réplication physique est exigée."""
    groups = crit.get("replication_physique_pour") or {}
    return any(category in cats for cats in groups.values())


def check(row, crit):
    """Renvoie la liste des critères permanents non remplis (vide = l'ETF entre)."""
    reasons = []
    category = row.get("category", "")
    up = f" {(row.get('name') or '').upper()} "
    if any(w in up for w in CRYPTO_WORDS):
        return ["crypto exclue"]
    if " ETN" in up:
        return ["ETN : ni ETF ni ETC"]
    dom = domicile(row["isin"])
    atype = row.get("asset_type", "")
    name = row.get("name", "")
    from .discover import EXCLUDE
    if any(w in up for w in EXCLUDE):
        reasons.append("levier, vente à découvert, crypto ou ETN")
    if crit["structure"] in ("ucits_et_etc_physiques", "ucits_seulement"):
        from .isin import EEA
        if dom == "US" or atype == "ETF US":
            reasons.append("fonds américain, pas UCITS")
        elif atype == "ETF" and dom not in EEA and dom not in ("JE", "GB", "XS", "CH"):
            reasons.append(f"fonds domicilié hors d'Europe ({dom}), pas UCITS")
        elif atype == "ETP crypto":
            reasons.append("ETP crypto : dette de l'émetteur, pas un fonds")
        elif atype == "ETC" or dom in ("JE", "GB", "XS", "CH"):
            if crit["structure"] == "ucits_seulement":
                reasons.append("ETC/ETP : pas un fonds UCITS")
            elif not is_physical_etc(name):
                reasons.append("ETC non adossé à du physique (contrats à terme ou swap)")
    if ("FUTURE" in up or " ETC" in up) and not is_physical_etc(name):
        reasons.append("ETC non adossé à du physique (contrats à terme ou swap)")
    if physical_required(category, crit) and (is_synthetic(name) or (row.get("replication_manual") or "").lower() == "synthétique"):
        reasons.append(f"réplication synthétique refusée pour {category}")
    if crit.get("distribution") == "capitalisant":
        acc = distribution(row)
        if acc is False:
            reasons.append("part distribuante")
        elif acc is None:
            reasons.append("capitalisation non confirmée")
    if crit.get("achetable_france") and buyable_in_france(row) is False:
        reasons.append("non achetable en France (part réservée aux investisseurs professionnels)")
    if crit.get("couverture_change") == "jamais" and hedging(name).startswith("Couvert"):
        reasons.append("part couverte en change")
    return reasons
