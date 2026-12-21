"""ESMA FIRDS : registre officiel et gratuit de TOUS les instruments admis à la négociation dans l'UE.

Le fichier hebdomadaire FULINS_C (organismes de placement collectif) liste chaque fonds coté sur
chaque bourse de l'UE (Xetra, Paris, Amsterdam, Milan, Madrid…). On ne garde que les ETF
(classification CFI commençant par « CE »), avec leurs places de cotation. Le fichier pèse plusieurs
centaines de Mo décompressé : il est lu en flux, sans jamais être chargé entier en mémoire.
"""
import datetime as dt
import tempfile
import zipfile
import xml.etree.ElementTree as ET
import requests

SOLR = "https://registers.esma.europa.eu/solr/esma_registers_firds_files/select"
UA = {"User-Agent": "ETF-Base (projet open source, usage personnel)"}

# Codes de marché (MIC) → nom lisible. Les autres places sont comptées sans être nommées.
VENUES = {"XETR": "Xetra", "XETA": "Xetra", "XFRA": "Francfort", "XSTU": "Stuttgart", "MUNC": "gettex",
          "XMUN": "Munich", "TGAT": "Tradegate", "XPAR": "Paris", "XAMS": "Amsterdam", "XBRU": "Bruxelles",
          "ETFP": "Milan", "XMIL": "Milan", "MTAA": "Milan", "XMAD": "Madrid", "BMEX": "Madrid",
          "XWBO": "Vienne", "XDUB": "Dublin", "XLIS": "Lisbonne", "XSTO": "Stockholm", "XHEL": "Helsinki",
          "XCSE": "Copenhague", "XOSL": "Oslo", "XWAR": "Varsovie", "XSWX": "SIX Suisse", "XVTX": "SIX Suisse"}


def latest_files(session=requests, days=21):
    """Liens du FULINS_C le plus récent (un fichier peut être découpé en plusieurs parties)."""
    since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    params = {"q": "*", "fq": f"publication_date:[{since}T00:00:00Z TO NOW]", "wt": "json",
              "rows": 500, "sort": "publication_date desc"}
    docs = session.get(SOLR, params=params, headers=UA, timeout=60).json()["response"]["docs"]
    fulins_c = [d for d in docs if str(d.get("file_name", "")).startswith("FULINS_C_")]
    if not fulins_c:
        raise RuntimeError("aucun fichier FULINS_C publié ces dernières semaines")
    date = max(d["file_name"].split("_")[2] for d in fulins_c)
    return sorted(d["download_link"] for d in fulins_c if d["file_name"].split("_")[2] == date)


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def parse_xml(stream, today=None):
    """Lit un XML FIRDS en flux et renvoie {isin: {name, currency, venues}} pour les ETF actifs."""
    today = (today or dt.date.today()).isoformat()
    out = {}
    for _, el in ET.iterparse(stream, events=("end",)):
        if _local(el.tag) != "RefData":
            continue
        gen, venue, terminated = {}, "", ""
        for child in el:
            name = _local(child.tag)
            if name == "FinInstrmGnlAttrbts":
                for sub in child:
                    if _local(sub.tag) in ("Id", "FullNm", "ClssfctnTp", "NtnlCcy") and sub.text:
                        gen.setdefault(_local(sub.tag), sub.text.strip())
            if name == "TradgVnRltdAttrbts":
                for sub in child:
                    if _local(sub.tag) == "Id" and sub.text:
                        venue = sub.text.strip()
                    if _local(sub.tag) == "TermntnDt" and sub.text:
                        terminated = sub.text.strip()[:10]
        el.clear()
        isin, cfi = gen.get("Id", ""), gen.get("ClssfctnTp", "")
        if len(isin) != 12 or not cfi.startswith("CE"):
            continue
        if terminated and terminated < today:
            continue
        rec = out.setdefault(isin, {"name": gen.get("FullNm", ""), "currency": gen.get("NtnlCcy", ""),
                                    "cfi": cfi, "venues": set()})
        if venue:
            rec["venues"].add(venue)
    return out


def cfi_distribution(cfi):
    """ISO 10962, ETF (« CE ») : 4e lettre = politique de distribution.
    G = capitalisation (croissance), I = distribution (revenu), J = mixte. Autre = inconnu."""
    if not cfi or len(cfi) < 4 or not cfi.startswith("CE"):
        return None
    return {"G": "capitalisant", "I": "distribuant", "J": "mixte"}.get(cfi[3])


def cfi_professional_only(cfi):
    """ISO 10962, ETF : 6e lettre Q ou Y = parts réservées aux investisseurs qualifiés ou professionnels."""
    return bool(cfi) and len(cfi) >= 6 and cfi.startswith("CE") and cfi[5] in ("Q", "Y")


def venue_labels(mics):
    names = sorted({VENUES[m] for m in mics if m in VENUES})
    other = len([m for m in mics if m not in VENUES])
    return ", ".join(names + ([f"+{other} autre(s)"] if other else []))


def load_etfs(session=requests):
    out = {}
    for url in latest_files(session):
        with tempfile.TemporaryFile() as tmp:
            with session.get(url, headers=UA, timeout=600, stream=True) as r:
                r.raise_for_status()
                for chunk in r.iter_content(1 << 20):
                    tmp.write(chunk)
            tmp.seek(0)
            with zipfile.ZipFile(tmp) as z:
                for member in z.namelist():
                    if member.lower().endswith(".xml"):
                        with z.open(member) as xml:
                            for isin, rec in parse_xml(xml).items():
                                cur = out.setdefault(isin, {**rec, "venues": set()})
                                cur["venues"] |= rec["venues"]
    if len(out) < 1000:
        raise RuntimeError(f"FIRDS : seulement {len(out)} ETF lus, format à revoir")
    return out
