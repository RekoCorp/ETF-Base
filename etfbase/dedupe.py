"""Anti-doublon : un même fonds n'apparaît qu'une fois, quelle que soit la part (Acc/Dist, devise).

Deux ISIN différents peuvent être le MÊME fonds en deux catégories de parts
(ex. « Amundi Core MSCI World Acc » et « … Dist »). Ils ne doivent pas occuper deux places
dans le tableau ni dans la sélection. À l'inverse, ces différences changent le produit et
restent séparées : la monnaie de l'indice (« € High Yield » ≠ « $ High Yield »), une lettre
d'indice (« China A » ≠ « China »), la couverture de change (« EUR Hedged »).

Part gardée : celle de ta base en priorité, puis capitalisante (LA LADA, ch. 69), puis frais
les plus bas, puis encours le plus élevé, puis la plus ancienne.
"""
import re

_UMBRELLA = re.compile(r"^.*?\b(PLC|ICAV|SICAV|FCP|SICAV-SIF)\b\s*[-–]\s*")
_PARENS = re.compile(r"\(([^)]*)\)")
_HEDGE = re.compile(r"\b(EUR|USD|GBP|CHF|JPY)[\s-]*HEDGED\b|\bHEDGED[\s-]*(EUR|USD|GBP|CHF|JPY)\b")
# Marqueurs de part, retirés seulement en FIN de nom (jamais au milieu, où ils décrivent l'indice).
_TRAILING = {"ACC", "DIST", "ACCUMULATING", "DISTRIBUTING", "CAPITALISATION", "DISTRIBUTION",
             "1C", "1D", "2C", "2D", "3C", "4C", "5C", "C", "D", "USD", "EUR", "GBP", "CHF",
             "DR", "SHARES", "SHARE", "CLASS", "INC", "INCOME", "UNHEDGED", "-", "S", "S-ACC", "S-DIST"}
# Abréviations des noms courts officiels (FIRDS) ramenées au mot complet, pour que la même part
# écrite de deux façons ne compte pas comme deux fonds.
_SYNONYMS = {"SP": "S&P", "SCRN": "SCREENED", "GOVT": "GOVERNMENT", "GOV": "GOVERNMENT",
             "CORP": "CORPORATE", "BD": "BOND", "EQ": "EQUITY", "INFO": "INFORMATION",
             "TECH": "TECHNOLOGY", "SM": "SMALL", "CAP": "CAP"}
_ACC_HINT = re.compile(r"\b(ACC|ACCUMULATING|ACCUMULATION|CAPITALISATION|CAPITALIZATION|CAPI|1C|2C|3C|\(C\))\b"
                       r"|\b(EUR|USD|GBP|CHF)[\s-]+C\s*$|[\s-]C\s*$")
_DIST_HINT = re.compile(r"\b(DIST|DISTRIBUTING|INC|INCOME|1D|2D|\(D\))\b")


def fund_key(name):
    n = (name or "").upper().replace("+", "&")
    n = _UMBRELLA.sub("", n)
    hedge = _HEDGE.search(n)
    hedge_tag = f"HEDGED-{hedge.group(1) or hedge.group(2)}" if hedge else ""
    n = _HEDGE.sub(" ", n)
    n = _PARENS.sub(" ", n)
    n = re.sub(r"\bUCITS\b|\bETF\b|\bETC\b|\bETP\b", " ", n)
    tokens = [_SYNONYMS.get(t, t) for t in re.sub(r"[^A-Z0-9&$€\-]+", " ", n).split()]
    while tokens and tokens[-1] in _TRAILING:
        tokens.pop()
    return " ".join(tokens + ([hedge_tag] if hedge_tag else []))


def is_accumulating(name):
    up = (name or "").upper()
    if _DIST_HINT.search(up):
        return False
    return True if _ACC_HINT.search(up) else None   # None = inconnu


def _rank(r):
    acc = is_accumulating(r.get("name"))
    ter = r.get("ter")
    aum = r.get("aum")
    try:
        ter = float(ter)
    except (TypeError, ValueError):
        ter = 9.0
    try:
        aum = float(aum)
    except (TypeError, ValueError):
        aum = 0.0
    return (0 if r.get("source") == "base" else 1,
            0 if acc is True else (1 if acc is None else 2),
            ter, -aum, r.get("history_start") or "9999")


def dedupe(rows):
    """Renvoie (lignes gardées, {isin gardé: [autres parts]}). Ne perd aucune donnée :
    les parts écartées sont listées sur la ligne gardée."""
    groups = {}
    for r in rows:
        k = fund_key(r.get("name"))
        if not k:
            k = r["isin"]
        groups.setdefault((k, r.get("category", "")), []).append(r)
    kept, others = [], {}
    for _, members in groups.items():
        members.sort(key=_rank)
        head = members[0]
        kept.append(head)
        if len(members) > 1:
            others[head["isin"]] = [{"isin": m["isin"], "name": m["name"]} for m in members[1:]]
    return kept, others
