"""La liste publiée sur GitHub : le meilleur ETF de chaque catégorie, avec ses caractéristiques clés.

Générée à chaque passage du robot, à partir des mêmes données que le site :
- LISTE.md : la liste complète (gagnant compte-titres et gagnant PEA de chaque catégorie) ;
- README.md : la même liste, insérée entre les balises LISTE:DEBUT et LISTE:FIN.
"""
from . import ROOT

START, END = "<!-- LISTE:DEBUT -->", "<!-- LISTE:FIN -->"
SHORT_HISTORY = 3  # ans : en dessous, le fonds n'a pas encore traversé un cycle de marché


def _money(v):
    if v is None:
        return "—"
    return f"{v / 1e9:.1f} Md€".replace(".", ",") if v >= 1e9 else f"{v / 1e6:.0f} M€"


def _pct(v, signed=False):
    if v is None:
        return "—"
    s = f"{v:+.1f}" if signed else f"{v:.2f}"
    return s.replace(".", ",") + " %"


def _age(r):
    a = r.get("age_years")
    if a is None:
        return "—"
    txt = f"{int(a)} ans" if a >= 2 else ("1 an" if a >= 1 else "< 1 an")
    return f"⚠️ {txt}" if a < SHORT_HISTORY else txt


def _repl(r):
    rep = (r.get("replication") or "").replace(" (présumé)", "")
    return rep.replace("Synthétique (swap)", "Swap").replace("Synthétique (PEA, présumé)", "Swap")


def winners(rows):
    """[(catégorie, enveloppe, ligne)] des gagnants n°1, triés par catégorie puis CTO avant PEA."""
    out = []
    for r in rows:
        for p in r.get("picks") or []:
            env, rank = p.split("#")
            if rank == "1":
                out.append((r["category"], env, r))
    return sorted(out, key=lambda t: (t[0], t[1] != "CTO"))


def table(rows):
    head = ("| Catégorie | Enveloppe | ETF | ISIN | Encours | Frais | Réplication | Devise | Historique "
            "| Perf. 5 ans / an | Pire baisse 5 ans |\n|---|---|---|---|--:|--:|---|---|--:|--:|--:|")
    lines = [head]
    for cat, env, r in winners(rows):
        name = f"[{r['name']}]({r['justetf_url']})" if r.get("justetf_url") else r["name"]
        lines.append("| " + " | ".join([
            cat, "PEA" if env == "PEA" else "Compte-titres", name, f"`{r['isin']}`",
            _money(r.get("aum_eur")), _pct(r.get("ter")), _repl(r), r.get("currency") or "—", _age(r),
            _pct(r.get("perf_5y_ann"), True), _pct(r.get("max_drawdown_5y"), True),
        ]) + " |")
    return "\n".join(lines)


def changed(chg):
    if not chg:
        return "_Aucun changement de gagnant ces 7 derniers jours._"
    out = ["**Ce qui a changé ces 7 derniers jours :**", ""]
    for date, cat, env, a, b in chg:
        envl = "PEA" if env == "PEA" else "compte-titres"
        d = f"{date[8:10]}/{date[5:7]}"
        if a and b:
            out.append(f"- {d} · {cat} ({envl}) : **{b['name']}** remplace {a['name']}")
        elif b:
            out.append(f"- {d} · {cat} ({envl}) : nouveau gagnant **{b['name']}**")
        else:
            out.append(f"- {d} · {cat} ({envl}) : {a['name']} n'est plus retenu, plus de gagnant")
    return "\n".join(out)


def block(rows, stats, chg=()):
    w = winners(rows)
    n_cat = len({c for c, _, _ in w})
    return "\n".join([
        f"_Mise à jour automatique le {stats['updated']} · {n_cat} catégories · "
        f"{stats['shown']} ETF retenus sur {stats['total']} examinés._",
        "",
        table(rows),
        "",
        changed(chg),
        "",
        "Choisi par le robot : le plus **diversifié**, puis le plus **gros fonds**, puis les frais les plus bas "
        "(voir [la règle](#le-meilleur-de-chaque-catégorie-configselectionyml)). "
        f"⚠️ = moins de {SHORT_HISTORY} ans d'historique. Performances passées en euros de la cotation suivie, "
        "sans garantie pour l'avenir. Tous les ETF et leurs filtres : **[le site](https://rekocorp.github.io/ETF-Base/)**.",
    ])


def write(rows, stats, chg=()):
    body = block(rows, stats, chg)
    (ROOT / "LISTE.md").write_text(
        "# La liste ETF Base RekoCorp\n\nLe meilleur ETF de chaque catégorie, pour le compte-titres et pour "
        "le PEA.\n\n" + body + "\n\n> Information, pas un conseil en investissement : lis le DIC de "
        "l'émetteur avant d'acheter.\n", encoding="utf-8")
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    if START in text and END in text:
        before, rest = text.split(START, 1)
        after = rest.split(END, 1)[1]
        readme.write_text(f"{before}{START}\n{body}\n{END}{after}", encoding="utf-8")
    return len(winners(rows))
