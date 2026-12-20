"""Filtre d'entrée : les critères PERMANENTS de config/criteres.yml.

Appliqué avant l'affichage et avant la sélection. Chaque ETF exclu garde la raison écrite,
consultable sur le site (« voir les exclus »), pour que le filtre reste vérifiable.
"""
import yaml
from . import CONFIG
from .dedupe import is_accumulating
from .isin import domicile


def load():
    return yaml.safe_load((CONFIG / "criteres.yml").read_text(encoding="utf-8"))


def is_physical_etc(name):
    up = (name or "").upper()
    return "PHYSICAL" in up or "PHYS." in up or " PHYS " in f" {up} "


def is_synthetic(name):
    up = (name or "").upper()
    return "SWAP" in up or "SYNTHETIC" in up


def hedging(name):
    up = (name or "").upper()
    if "HEDGED" not in up:
        return "Non couvert"
    for ccy in ("EUR", "USD", "GBP", "CHF"):
        if f"{ccy} HEDGED" in up or f"HEDGED {ccy}" in up or f"{ccy}-HEDGED" in up:
            return f"Couvert {ccy}"
    return "Couvert"


def distribution(row):
    """Part capitalisante ? Ta base fait foi (colonne distribution), sinon le nom de la part."""
    manual = (row.get("distribution_manual") or "").strip().lower()
    if manual in ("capitalisant", "acc"):
        return True
    if manual in ("distribuant", "dist"):
        return False
    return is_accumulating(row.get("name"))


def check(row, role, crit):
    """Renvoie la liste des critères permanents non remplis (vide = l'ETF entre)."""
    reasons = []
    dom = domicile(row["isin"])
    atype = row.get("asset_type", "")
    name = row.get("name", "")
    if crit["structure"] in ("ucits_et_etc_physiques", "ucits_seulement"):
        if dom == "US" or atype == "ETF US":
            reasons.append("fonds américain, pas UCITS")
        elif atype == "ETP crypto" or role == "Crypto":
            reasons.append("ETP crypto : dette de l'émetteur, pas un fonds")
        elif atype == "ETC" or dom in ("JE", "GB", "XS", "CH"):
            if crit["structure"] == "ucits_seulement":
                reasons.append("ETC/ETP : pas un fonds UCITS")
            elif not is_physical_etc(name):
                reasons.append("ETC non adossé à du physique (contrats à terme ou swap)")
    if role in (crit.get("replication_physique_pour") or []) and is_synthetic(name):
        reasons.append(f"réplication synthétique refusée pour la brique {role}")
    if crit.get("distribution") == "capitalisant" and distribution(row) is False:
        reasons.append("part distribuante")
    if crit.get("couverture_change") == "jamais" and hedging(name).startswith("Couvert"):
        reasons.append("part couverte en change")
    return reasons
