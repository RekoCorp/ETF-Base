"""Conversion des encours en euros, pour comparer des fonds publiés en devises différentes.

Yahoo publie l'encours dans la devise du fonds (USD, JPY…). Sans conversion, un fonds en yens
paraît 160 fois plus gros. Taux : data/fx.json (rafraîchi par etfbase.update), sinon repli fixe.
Devise du fonds : celle de ta base, sinon celle écrite dans le nom de la part (« JPY », « USD »…).
"""
import json
import re
from . import DATA

FALLBACK = {"EUR": 1.0, "USD": 1.10, "GBP": 0.85, "CHF": 0.93, "JPY": 165.0}   # unités pour 1 €
_CCY = re.compile(r"(?<![A-Z])(USD|EUR|GBP|CHF|JPY)(?![A-Z])")


def rates():
    try:
        return {**FALLBACK, **json.loads((DATA / "fx.json").read_text(encoding="utf-8"))}
    except (FileNotFoundError, ValueError):
        return dict(FALLBACK)


_RATES = None


def fund_currency(name, declared=""):
    if declared in FALLBACK:
        return declared
    found = _CCY.findall((name or "").upper())
    return found[-1] if found else "EUR"


def aum_eur(aum, name, declared=""):
    global _RATES
    if aum in (None, ""):
        return None
    _RATES = _RATES or rates()
    return float(aum) / _RATES.get(fund_currency(name, declared), 1.0)


def refresh(history):
    """Appelé par etfbase.update : enregistre les taux du jour (Yahoo, paires EURxxx=X)."""
    out = {}
    for ccy in ("USD", "GBP", "CHF", "JPY"):
        h = history(f"EUR{ccy}=X", "5d")
        if h is not None and len(h.dropna()):
            out[ccy] = round(float(h.dropna().iloc[-1]), 4)
    if out:
        (DATA / "fx.json").write_text(json.dumps(out), encoding="utf-8")
    return out
