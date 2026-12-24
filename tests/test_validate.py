import yaml
from etfbase import CONFIG
from etfbase.model import load_curated
from etfbase.validate import check

CFG = yaml.safe_load((CONFIG / "categories.yml").read_text(encoding="utf-8"))
CATS, REGS = set(CFG["categories"]), set(CFG["regions"])
BASE = dict(isin="FR0011550185", name="BNP Paribas Easy S&P 500 UCITS ETF", category="Actions USA",
            asset_type="ETF", issuer="BNP Paribas", ticker="ESE", fund_currency="EUR", pea="true",
            region="USA", ter="0.14", aum_manual_eur="", aum_manual_date="", distribution="", replication="", liquidity_manual="", status="active", comment="", reviewed_on="")


def test_real_data_is_clean():
    errors, _ = check(load_curated(), CATS, REGS)
    assert errors == []


def test_pea_outside_eea_rejected():
    errors, _ = check([dict(BASE, isin="US46140H1068", status="not_eu_retail")], CATS, REGS)
    assert any("hors EEE" in e for e in errors)


def test_etc_cannot_be_pea():
    errors, _ = check([dict(BASE, asset_type="ETC")], CATS, REGS)
    assert any("PEA" in e for e in errors)


def test_duplicate_and_bad_ter():
    errors, _ = check([BASE, dict(BASE, ter="12")], CATS, REGS)
    assert any("double" in e for e in errors) and any("TER" in e for e in errors)


def test_old_manual_fund_size_expires():
    import datetime as dt
    from etfbase.pool import manual_aum_fresh
    today = dt.date(2028, 12, 1)
    assert manual_aum_fresh("2027-12-01", today)
    assert not manual_aum_fresh("2026-12-01", today)
    assert not manual_aum_fresh("", today)
