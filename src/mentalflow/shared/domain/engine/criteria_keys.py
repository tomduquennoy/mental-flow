"""Clé stable d'un critère personnel créé dans l'appli, à partir de son nom."""

from __future__ import annotations

import re
import unicodedata

MAX_KEY_LENGTH = 48


def criterion_key_from_label(label: str, taken: set[str]) -> str:
    """« Méditation (min) » donne « meditation_min » ; un suffixe évite toute clé déjà prise."""
    ascii_label = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "_", ascii_label.lower()).strip("_")[:MAX_KEY_LENGTH] or "critere"
    key, suffix = base, 2
    while key in taken:
        key = f"{base}_{suffix}"
        suffix += 1
    return key
