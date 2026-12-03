from __future__ import annotations

from typing import Any

NUANCIER_VERSION = 1

NUANCIER_KEYS = ("version", "polices", "couleurs", "pictogrammes")


def empty_nuancier() -> dict[str, Any]:
    """Retourne un nuancier de charte vide (structure attendue par le modèle)."""
    return {
        "version": NUANCIER_VERSION,
        "polices": [],
        "couleurs": [],
        "pictogrammes": [],
    }


def merge_nuancier(
    existing: dict[str, Any] | None, new: dict[str, Any] | None
) -> dict[str, Any]:
    """Fusionne un nuancier existant avec un nuancier reçu de l'API.

    Les clés de premier niveau inconnues de ``existing`` (anciens nuanciers
    plats, par exemple ``{"KANDINSKY": "Pantone 7409 C"}``) sont conservées :
    seule la portion ``new`` écrase les clés qu'elle définit.
    """
    merged: dict[str, Any] = {}
    if isinstance(existing, dict):
        merged.update(existing)
    if isinstance(new, dict):
        merged.update(new)
    return merged
