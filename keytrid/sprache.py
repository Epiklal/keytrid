"""Deutsch oder Englisch. Im Code stehen die deutschen Texte, die englischen in sprache_en.py."""
import json
import os

from .system import einstellungsordner, systemsprache


def _gewuenscht():
    """Einstellung der App, sonst die Sprache des Systems."""
    try:
        with open(os.path.join(einstellungsordner(), "config.json"), encoding="utf-8") as f:
            wahl = json.load(f)["app"]["sprache"]
        if wahl in ("de", "en"):
            return wahl
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return systemsprache()


SPRACHE = os.environ.get("APP_SPRACHE") or _gewuenscht()
ENGLISCH = SPRACHE != "de"
if ENGLISCH:
    from .sprache_en import TEXTE
else:
    TEXTE = {}


def tr(text):
    """Übersetzt einen Text. Hinter @ kann stehen, was gemeint ist, wenn ein Wort zwei Bedeutungen hat."""
    return TEXTE.get(text) or text.split("@", 1)[0]
