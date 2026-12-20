"""Deutsche Börse Xetra : fichier public "All tradable instruments" (mis à jour chaque jour).

Xetra liste plus de 2 300 ETF : c'est le meilleur recensement gratuit du marché européen.
Il sert à (1) confirmer qu'un ETF est toujours coté, (2) découvrir les nouveaux.
"""
import csv
import io
import re
from urllib.parse import urljoin
import requests

UA = {"User-Agent": "ETF-Base (projet open source, usage personnel)"}
FUND_WORDS = ("ETF", "ETC", "ETN", "ETP", "EXCHANGE TRADED")


def find_csv_url(cfg):
    html = requests.get(cfg["page_url"], headers=UA, timeout=30).text
    m = re.search(cfg["csv_link_pattern"], html)
    if not m:
        raise RuntimeError("Lien du CSV Xetra introuvable : la page a changé, ajuste csv_link_pattern")
    return urljoin(cfg["page_url"], m.group(1))


def parse(text):
    """Le CSV a quelques lignes de métadonnées avant l'en-tête et utilise ';'."""
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if "ISIN" in l.split(";"))
    reader = csv.DictReader(io.StringIO("\n".join(lines[start:])), delimiter=";")
    out = {}
    for row in reader:
        isin = (row.get("ISIN") or "").strip()
        if not isin:
            continue
        blob = " ".join(str(v) for v in row.values() if v).upper()
        if not any(w in blob for w in FUND_WORDS):
            continue
        out[isin] = {
            "name": (row.get("Instrument") or "").strip(),
            "mnemonic": (row.get("Mnemonic") or "").strip(),
        }
    return out


def load_etps(cfg):
    resp = requests.get(find_csv_url(cfg), headers=UA, timeout=120)
    resp.raise_for_status()
    return parse(resp.content.decode("utf-8-sig", errors="replace"))
