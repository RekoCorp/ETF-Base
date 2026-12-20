"""Validation ISIN (ISO 6166) : format + clé de contrôle Luhn."""
import re

_ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")

# Domiciles de l'Espace économique européen : condition nécessaire (pas suffisante) du PEA.
EEA = {"AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR", "HR", "HU",
       "IE", "IS", "IT", "LI", "LT", "LU", "LV", "MT", "NL", "NO", "PL", "PT", "RO", "SE",
       "SI", "SK"}


def is_valid_isin(isin: str) -> bool:
    if not isinstance(isin, str) or not _ISIN_RE.match(isin):
        return False
    digits = "".join(str(int(c, 36)) for c in isin[:-1])
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return (10 - total % 10) % 10 == int(isin[-1])


def domicile(isin: str) -> str:
    """Pays de l'ISIN (≈ pays de domiciliation du fonds pour un ETF)."""
    return isin[:2]
