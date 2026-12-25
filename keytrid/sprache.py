"""Deutsch oder Englisch. Im Code stehen die deutschen Texte, die englischen in sprache_en.py."""
import json
import os

from .name import KENNUNG


def _gewuenscht():
    """Einstellung der App, sonst die Sprache des Systems."""
    ordner = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    try:
        with open(os.path.join(ordner, KENNUNG, "config.json"), encoding="utf-8") as f:
            wahl = json.load(f)["app"]["sprache"]
        if wahl in ("de", "en"):
            return wahl
    except (OSError, ValueError, KeyError, TypeError):
        pass
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        wert = os.environ.get(name, "")
        if wert:
            return "de" if wert.lower().startswith("de") else "en"
    return "en"


SPRACHE = os.environ.get("APP_SPRACHE") or _gewuenscht()
ENGLISCH = SPRACHE != "de"
if ENGLISCH:
    from .sprache_en import TEXTE
else:
    TEXTE = {}


def tr(text):
    """Übersetzt einen Text. Hinter @ kann stehen, was gemeint ist, wenn ein Wort zwei Bedeutungen hat."""
    return TEXTE.get(text) or text.split("@", 1)[0]
