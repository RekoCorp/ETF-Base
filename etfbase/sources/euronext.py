"""Euronext : liste officielle des ETF cotés (Paris, Amsterdam…).

Indispensable pour les ETF éligibles au PEA, souvent cotés seulement à Paris et donc absents
de Xetra. Le site propose un export ; on le demande en CSV. Toute erreur remonte à l'appelant,
qui continue avec Xetra seul et le signale dans le rapport.
"""
import csv
import io
import requests

URL = "https://live.euronext.com/pd_es/data/etfs/download"
UA = {"User-Agent": "ETF-Base (projet open source, usage personnel)"}


def parse(text):
    lines = [l for l in text.splitlines() if l.strip()]
    start = next((i for i, l in enumerate(lines) if "ISIN" in l.upper()), None)
    if start is None:
        raise RuntimeError("export sans ligne de données (Euronext exige une session de navigateur) : "
                           "les ETF cotés seulement à Paris ne sont pas découverts automatiquement")
    sample = lines[start]
    delim = ";" if sample.count(";") >= sample.count(",") else ","
    reader = csv.DictReader(io.StringIO("\n".join(lines[start:])), delimiter=delim)
    out = {}
    for row in reader:
        row = {(k or "").strip().strip('"'): (v or "").strip().strip('"') for k, v in row.items()}
        isin = next((v for k, v in row.items() if k.upper() == "ISIN"), "")
        if len(isin) != 12:
            continue
        name = next((v for k, v in row.items() if k.upper() in ("NAME", "NOM", "INSTRUMENT")), "")
        symbol = next((v for k, v in row.items() if k.upper() in ("SYMBOL", "SYMBOLE", "TICKER")), "")
        market = next((v for k, v in row.items() if k.upper() in ("MARKET", "MARCHÉ", "MARCHE", "MIC")), "")
        out.setdefault(isin, {"name": name, "mnemonic": symbol, "market": market})
    return out


def load_etfs(mics=("XPAR", "XAMS")):
    resp = requests.post(URL, params={"mics": ",".join(mics), "display_datapoints": "dp_etfs",
                                      "display_filters": "df_etfs"},
                         data={"args[fe_type]": "csv", "args[fe_decimal_separator]": ".",
                               "args[fe_date_format]": "d/m/Y"},
                         headers=UA, timeout=120)
    resp.raise_for_status()
    out = parse(resp.content.decode("utf-8-sig", errors="replace"))
    if len(out) < 100:
        raise RuntimeError(f"export Euronext inattendu ({len(out)} lignes) : format à revoir")
    return out
