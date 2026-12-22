"""Caminhos persistentes; duas gerações gerenciadas, dados fora delas."""
import sys
from pathlib import Path

def pasta_app():
    if not getattr(sys, "frozen", False):
        return Path(__file__).resolve().parent
    p = Path(sys.executable).parent
    if p.name in ("A", "B") and p.parent.name == "App":
        return p.parent.parent
    return p
