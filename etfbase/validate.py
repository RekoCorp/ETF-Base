"""Contrôle qualité de la table curée. Bloque la CI en cas d'erreur.

Usage : python -m etfbase.validate
"""
import sys
import yaml
from . import CONFIG
from .isin import is_valid_isin, domicile, EEA
from .model import load_curated, STATUSES, CURATED_FIELDS


from .criteria import is_pea_name

# Un encours saisi à la main vieillit : au-delà de 18 mois, il n'est plus utilisé (le site
# repasse sur Yahoo, ou cache l'ETF si Yahoo ne sait pas), pour ne jamais afficher un chiffre périmé.
MANUAL_AUM_MAX_DAYS = 548


def check(rows, categories, regions):
    errors, warnings = [], []
    seen = set()
    for i, r in enumerate(rows, start=2):  # ligne 1 = en-tête
        where = f"ligne {i} ({r.get('isin')} {r.get('name', '')[:40]})"
        missing = [c for c in CURATED_FIELDS if c not in r]
        if missing:
            errors.append(f"{where}: colonnes manquantes {missing}")
            continue
        isin = r["isin"]
        if not is_valid_isin(isin):
            errors.append(f"{where}: ISIN invalide (format ou clé de contrôle)")
        if isin in seen:
            errors.append(f"{where}: ISIN en double")
        seen.add(isin)
        if r["category"] not in categories:
            errors.append(f"{where}: catégorie inconnue '{r['category']}' (voir config/categories.yml)")
        if r["region"] not in regions:
            errors.append(f"{where}: région inconnue '{r['region']}'")
        if r["status"] not in STATUSES:
            errors.append(f"{where}: statut '{r['status']}' hors {sorted(STATUSES)}")
        if r.get("aum_manual_eur"):
            try:
                float(r["aum_manual_eur"])
            except ValueError:
                errors.append(f"{where}: aum_manual_eur doit être un nombre en euros")
            if not r.get("aum_manual_date"):
                errors.append(f"{where}: aum_manual_date obligatoire avec un encours saisi à la main")
            else:
                import datetime as _dt
                try:
                    age = (_dt.date.today() - _dt.date.fromisoformat(r["aum_manual_date"])).days
                except ValueError:
                    errors.append(f"{where}: aum_manual_date doit être une date AAAA-MM-JJ")
                else:
                    if age < -1:
                        errors.append(f"{where}: aum_manual_date dans le futur")
                    elif age > MANUAL_AUM_MAX_DAYS:
                        warnings.append(f"{where}: encours saisi il y a {age // 30} mois, plus utilisé "
                                        "(trop ancien) : relève le chiffre actuel chez l'émetteur")
                    elif age > 365:
                        warnings.append(f"{where}: encours saisi il y a plus d'un an : à revérifier")
        if r.get("replication", "") not in ("", "physique", "synthétique"):
            errors.append(f"{where}: replication doit valoir physique, synthétique ou rester vide")
        if r.get("distribution", "") not in ("", "capitalisant", "distribuant"):
            errors.append(f"{where}: distribution doit valoir capitalisant, distribuant ou rester vide")
        if r["pea"] not in ("true", "false"):
            errors.append(f"{where}: pea doit valoir true/false")
        try:
            ter = float(r["ter"])
            if not 0 <= ter <= 3:
                errors.append(f"{where}: TER {ter} % hors plage plausible [0 ; 3]")
        except ValueError:
            errors.append(f"{where}: TER non numérique '{r['ter']}'")

        dom = domicile(isin)
        if r["pea"] == "true" and dom not in EEA:
            errors.append(f"{where}: marqué PEA alors que domicilié hors EEE ({dom})")
        if r["pea"] == "true" and r["asset_type"] != "ETF":
            errors.append(f"{where}: un {r['asset_type']} n'est pas éligible au PEA")
        if dom == "US" and r["status"] != "not_eu_retail":
            warnings.append(f"{where}: fonds US, normalement inaccessible aux particuliers UE (PRIIPs)")
        if dom == "US" and "UCITS" in r["name"].upper():
            errors.append(f"{where}: 'UCITS' dans le nom d'un fonds domicilié aux USA")
        if is_pea_name(r["name"]) and r["pea"] != "true":
            warnings.append(f"{where}: 'PEA' dans le nom mais pea=false")
    return errors, warnings


def main():
    cfg = yaml.safe_load((CONFIG / "categories.yml").read_text(encoding="utf-8"))
    errors, warnings = check(load_curated(), set(cfg["categories"]), set(cfg["regions"]))
    for w in warnings:
        print("AVERTISSEMENT", w)
    for e in errors:
        print("ERREUR", e)
    print(f"{len(errors)} erreur(s), {len(warnings)} avertissement(s)")
    from . import REPORTS
    REPORTS.mkdir(exist_ok=True)
    body = ["# À vérifier dans data/etfs.csv", "",
            "Écrit par le robot à chaque passage.", ""]
    body += [f"- ❌ {e}" for e in errors] + [f"- ⚠️ {w}" for w in warnings] or ["Rien à vérifier. ✅"]
    (REPORTS / "a-verifier.md").write_text("\n".join(body) + "\n", encoding="utf-8")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
