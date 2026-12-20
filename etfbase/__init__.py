"""ETF-Base : base d'ETF curée, mise à jour automatiquement depuis des sources gratuites."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CONFIG = ROOT / "config"
DOCS = ROOT / "docs"
REPORTS = ROOT / "reports"
