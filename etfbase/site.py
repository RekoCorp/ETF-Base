"""Construit le site GitHub Pages : docs/data.json + docs/index.html (tableau filtrable).

Usage : python -m etfbase.site
"""
import json
import datetime as dt
from . import DOCS, ROOT
from .isin import domicile
from . import CONFIG, DATA
import yaml
from . import lada
from .model import load_curated, load_metrics

NUM = ["ter", "last_price", "aum", "aum_eur", "perf_1m", "perf_5y", "perf_10y", "perf_10y_ann", "perf_1y", "perf_3y_ann", "perf_5y_ann", "vol_1y",
       "max_drawdown_5y", "ma7y_gap_pct", "corr_world_1y", "corr_portfolio_1y", "avg_volume_3m"]


LCFG = lada.load_cfg()
BASE_VENUES = {}
BASELINE = ""
from .select import load_rule as _load_rule
RULE = _load_rule()
ISSUERS = yaml.safe_load((CONFIG / "issuers.yml").read_text(encoding="utf-8")) or {}
GUESS = [("ISHS", "iShares"), ("ISHARES", "iShares"), ("AMUNDI", "Amundi"), ("AM.", "Amundi"), ("XTR", "Xtrackers"),
         ("VANGUARD", "Vanguard"), ("VANG", "Vanguard"), ("INVESCO", "Invesco"), ("SPDR", "SPDR"), ("SSGA", "SPDR"),
         ("WISDOMTREE", "WisdomTree"), ("HSBC", "HSBC"), ("BNP", "BNP Paribas"), ("FRANKLIN", "Franklin"),
         ("VANECK", "VanEck"), ("GLOBAL X", "Global X"), ("L&G", "L&G"), ("L+G", "L&G"), ("LEGAL", "L&G")]


from .criteria import is_pea_name


def guess_issuer(name):
    up = name.upper()
    return next((iss for key, iss in GUESS if up.startswith(key) or f" {key}" in f" {up}"), "")


def links(isin, issuer):
    from urllib.parse import quote
    cfg = ISSUERS.get(issuer, {})
    if cfg.get("direct"):
        issuer_url = cfg["direct"].format(isin=isin)
    else:
        q = f"\\ {isin} site:{cfg['domain']}" if cfg.get("domain") else f"\\ {isin} ETF factsheet"
        issuer_url = "https://duckduckgo.com/?q=" + quote(q)
    return {"issuer_url": issuer_url, "issuer_direct": bool(cfg.get("direct")),
            "justetf_url": f"https://www.justetf.com/fr/etf-profile.html?isin={isin}"}


def _json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return default


def _criteria_text():
    from . import criteria
    c = criteria.load()
    structure = {"ucits_et_etc_physiques": "fonds UCITS + ETC adossés à du physique (fonds US et ETP crypto exclus)",
                 "ucits_seulement": "fonds UCITS uniquement", "tout": "toutes structures"}[c["structure"]]
    rep = ", ".join(c.get("replication_physique_pour") or []) or "aucune brique"
    dist = {"capitalisant": "parts capitalisantes uniquement, capitalisation confirmée par le registre ESMA, ta base ou le nom de la part",
            "tout": "capitalisantes et distribuantes"}.get(c["distribution"], c["distribution"])
    hedge = {"afficher": "parts couvertes et non couvertes, signalées dans la colonne Change",
             "jamais": "parts non couvertes uniquement"}.get(c["couverture_change"], c["couverture_change"])
    return {"date": str(c.get("date", "")), "items": [
        ["Structure", "UCITS + ETC physiques"], ["Type", "ETF et ETC, sans crypto ni ETN"],
        ["Distribution", "capitalisant confirmé"], ["Réplication physique", rep.replace(", ", " et ").replace("Or", "or").replace("Obligations", "obligations")],
        ["Change", "couvert ou non (colonne Change)"],
        ["Achetable en France", "ouvert aux particuliers, coté en France ou sur une plateforme européenne ou suisse"],
        ["Encours", "≥ 100 M€, réexaminé à chaque mise à jour"]]}


def build_selection():
    import csv
    path = DATA / "selection.csv"
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["role"] = lada.role_of(r["category"], LCFG, r["isin"])
    return rows


def build_dashboard():
    pf = yaml.safe_load((CONFIG / "portfolio.yml").read_text(encoding="utf-8")) or {}
    return lada.dashboard(pf.get("positions") or [], LCFG, _json(DATA / "portfolio_corr.json", []))


from .fx import aum_eur as _aum_eur



def share_currency(row):
    """Devise de la part : registre ESMA (FIRDS) d'abord, puis ta base, puis la devise écrite dans le nom."""
    import re
    if row.get("currency"):
        return row["currency"]
    if row.get("source") == "base" and row.get("fund_currency"):
        return row["fund_currency"]
    found = re.findall(r"(?<![A-Z])(USD|EUR|GBP|CHF|JPY)(?![A-Z])", (row.get("name") or "").upper())
    return found[-1] if found else ""


def m_aum(metrics, isin):
    v = metrics.get(isin, {}).get("aum", "")
    return float(v) if v not in ("", None) else None


def build_rows():
    global BASE_VENUES, BASELINE
    from .model import load_candidates as _lc
    _f = sorted(c["found_on"] for c in _lc() if c.get("found_on"))
    BASELINE = _f[0] if _f else ""
    BASE_VENUES = _json(DATA / "base_venues.json", {})
    metrics = load_metrics()
    rows = []
    for r in load_curated():
        row = dict(r)
        row.update(metrics.get(r["isin"], {}))
        row["domicile"] = domicile(r["isin"])
        row["pea"] = r["pea"] == "true"
        for k in NUM:
            v = row.get(k, "")
            row[k] = float(v) if v not in ("", None) else None
        row["role"] = lada.role_of(r["category"], LCFG, r["isin"])
        row["source"] = "base"
        row.update(BASE_VENUES.get(r["isin"], {}))
        row["aum_eur"] = _aum_eur(m_aum(metrics, r["isin"]), r["name"], r.get("fund_currency"))
        row["aum_source"] = "Yahoo Finance, converti en euros" if row["aum_eur"] is not None else ""
        # Un encours vérifié et daté dans ta base passe AVANT Yahoo (qui confond parfois avec le fonds américain).
        if r.get("aum_manual_eur"):
            row["aum_eur"] = float(r["aum_manual_eur"])      # saisi dans ta base (date dans aum_manual_date)
            row["aum_source"] = f"saisi dans la base le {r.get('aum_manual_date', '')}"
        row.update(links(r["isin"], r["issuer"]))
        p, n, fails, unknown = lada.support_checks(r, metrics.get(r["isin"], {}), LCFG)
        row["ch69"] = f"{p}/{n}" if n else "—"
        row["ch69_ok"] = n > 0 and p == n
        row["ch69_notes"] = "; ".join(fails + [f"{u} inconnu(e)" for u in unknown])
        rows.append(row)
    from .model import load_candidates
    known = {x["isin"] for x in rows}
    for c in load_candidates():
        if c["isin"] in known or not c.get("suggested_category"):
            continue
        row = {k: c.get(k, "") for k in ("isin", "name", "aum", "history_start", "perf_1m", "perf_1y", "perf_3y_ann",
                                          "venues", "sources", "enriched_on", "cfi", "currency", "official_name",
                                          "perf_5y", "perf_10y", "perf_10y_ann",
                                          "vol_1y", "max_drawdown_5y", "yahoo_symbol", "found_on")}
        issuer = guess_issuer(c["name"])
        row.update(category=c["suggested_category"], ticker=c.get("mnemonic", ""), issuer=issuer,
                   asset_type="ETF", fund_currency="", region="", ter=c.get("ter", ""), status="active",
                   comment=f"Découvert automatiquement sur Xetra le {c.get('found_on', '')}.", source="auto",
                   domicile=domicile(c["isin"]), pea=is_pea_name(c["name"]))
        row["role"] = lada.role_of(row["category"], LCFG, c["isin"])
        row["aum_eur"] = _aum_eur(c.get("aum"), c["name"], "")
        row["aum_source"] = "Yahoo Finance, converti en euros" if row["aum_eur"] is not None else ""
        p, n, fails, unknown = lada.support_checks(row if row["ter"] else dict(row, ter="0"), c, LCFG)
        row["ch69"] = f"{p}/{n}" if n else "—"
        row["ch69_ok"] = n > 0 and p == n
        row["ch69_notes"] = "; ".join(fails + [f"{u} inconnu(e)" for u in unknown] + ([] if row["ter"] else ["TER inconnu"]))
        row.update(links(c["isin"], issuer))
        for k in NUM:
            v = row.get(k, "")
            row[k] = float(v) if v not in ("", None) else None
        rows.append(row)
    # 1) Critères permanents (config/criteres.yml) : filtre d'entrée, AVANT l'anti-doublon,
    #    pour qu'une part distribuante exclue ne masque pas la part capitalisante du même fonds.
    from . import criteria
    crit = criteria.load()
    for row in rows:
        row["distribution_manual"] = row.get("distribution", "")
        row["replication_manual"] = row.get("replication", "") if row.get("source") == "base" else ""
        acc = criteria.distribution(row)
        row["distribution"] = "Capitalisant" if acc else ("Distribuant" if acc is False else "À vérifier")
        row["hedging"] = criteria.hedging(row.get("name"))
        row["gate"] = criteria.check(row, row["role"], crit)
        # Encours : critère dynamique, recalculé à chaque passage (pas de liste noire).
        floor = crit.get("encours_min_eur") or 0
        if floor and row.get("aum_eur") is None:
            row["gate"].append("encours inconnu : en attente de données")
        elif floor and row["aum_eur"] < floor:
            row["gate"].append(f"encours {row['aum_eur'] / 1e6:.0f} M€ < {floor / 1e6:.0f} M€ (réexaminé à chaque mise à jour)")
        row["distribution_source"] = criteria.distribution_source(row)
        row["currency"] = share_currency(row)
        if row.get("asset_type") not in ("ETF", "ETC") and "type" not in " ".join(row["gate"]):
            row["gate"].append("type ni ETF ni ETC")
        from .select import diversification, load_rule
        row["diversification"] = diversification(row, RULE)[1]
        row["replication"] = criteria.replication(row)
    passed = [r for r in rows if not r["gate"]]
    excluded = [r for r in rows if r["gate"]]
    # 2) Anti-doublon : une seule ligne par fonds ; les autres parts sont listées sur la ligne gardée.
    from .dedupe import dedupe
    passed, others = dedupe(passed)
    rows = passed + excluded
    for row in rows:
        row["other_classes"] = others.get(row["isin"], [])
        found = row.get("found_on")
        row["is_new"] = bool(found) and found > BASELINE and (dt.date.today() - dt.date.fromisoformat(found)).days <= 30
    # Badges de sélection
    for s in build_selection():
        for row in rows:
            if row["isin"] == s["isin"]:
                row.setdefault("picks", []).append(f"{s['envelope']}#{s['rank']}")
    for row in rows:
        row["picks"] = sorted(row.get("picks", []))
        row["is_winner"] = any(p.endswith("#1") for p in row["picks"])
        start = row.get("history_start")
        row["age_years"] = round((dt.date.today() - dt.date.fromisoformat(start)).days / 365.25, 1) if start else None
    # Meilleur TER par catégorie, parmi les ETF achetables
    best = {}
    for row in rows:
        if row["status"] == "active" and row["ter"] is not None:
            c = row["category"]
            best[c] = min(best.get(c, 99), row["ter"])
    for row in rows:
        row["best_ter"] = row["status"] == "active" and row["ter"] == best.get(row["category"])
    return rows


def main():
    DOCS.mkdir(exist_ok=True)
    from zoneinfo import ZoneInfo
    rows = build_rows()
    shown = [r for r in rows if not r["gate"] and r.get("status") == "active"]
    founds = sorted(r["found_on"] for r in rows if r.get("found_on"))
    baseline = founds[0] if founds else ""
    month_ago = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    # « Ajoutés » = apparus après l'inventaire initial, au cours des 30 derniers jours.
    added = [r for r in shown if r.get("found_on") and r["found_on"] > baseline and r["found_on"] >= month_ago]
    stats = {"updated": dt.datetime.now(ZoneInfo("Europe/Paris")).strftime("%d/%m/%Y à %H:%M"),
             "added_30d": len(added), "shown": len(shown), "total": len(rows), "baseline": baseline,
             "hidden_aum": sum(1 for r in rows if any(g.startswith("encours") for g in r["gate"]))}
    payload = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "stats": stats,
               "generated_iso": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "rows": shown, "regime": _json(DATA / "regime.json", None),
               "criteria": _criteria_text(),
               "dashboard": build_dashboard(), "selection": build_selection()}
    (DOCS / "data.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    html = (ROOT / "etfbase" / "template.html").read_text(encoding="utf-8")
    (DOCS / "index.html").write_text(html, encoding="utf-8")
    import shutil
    for f in (ROOT / "etfbase" / "static").iterdir():   # manifeste, service worker, icônes
        shutil.copy(f, DOCS / f.name)
    from . import feed, liste
    hist = feed.record(shown)
    (DOCS / "nouveautes.xml").write_text(feed.rss(shown, hist), encoding="utf-8")
    n = liste.write(shown, stats, feed.changes(hist, days=7))
    print(f"docs/ généré : {len(payload['rows'])} lignes ; LISTE.md et README : {n} gagnants")


if __name__ == "__main__":
    main()
