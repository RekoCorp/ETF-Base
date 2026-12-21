"""SIX Swiss Exchange : liste publique des produits cotés en Suisse (service « ref.csv »).

Complète le registre ESMA, qui ne couvre que l'Union européenne. On ne garde que les ETF
(ProductLine = « ET »). Les noms SIX sont abrégés : le nom complet vient ensuite d'ESMA ou de Yahoo.
"""
import csv
import io
import requests

URL = "https://www.six-group.com/fqs/ref.csv"
UA = {"User-Agent": "ETF-Base (projet open source, usage personnel)"}
FIELDS = "ShortName,ISIN,TradingBaseCurrency,ProductLine,ValorSymbol,IssuerNameFull"


def parse(text):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), delimiter=";")
    out = {}
    for row in reader:
        if (row.get("ProductLine") or "").strip() != "ET":
            continue
        isin = (row.get("ISIN") or "").strip()
        if len(isin) != 12:
            continue
        out.setdefault(isin, {"name": (row.get("ShortName") or "").strip(),
                              "mnemonic": (row.get("ValorSymbol") or "").strip(),
                              "currency": (row.get("TradingBaseCurrency") or "").strip(),
                              "issuer": (row.get("IssuerNameFull") or "").strip(),
                              "venues": {"XSWX"}})
    return out


def load_etfs():
    params = {"select": FIELDS, "where": "PortalSegment=FU", "orderby": "ShortName", "page": 1, "pagesize": 99999}
    resp = requests.get(URL, params=params, headers=UA, timeout=120)
    resp.raise_for_status()
    out = parse(resp.content.decode("utf-8", errors="replace"))
    if len(out) < 300:
        raise RuntimeError(f"SIX : seulement {len(out)} ETF lus, format à revoir")
    return out
