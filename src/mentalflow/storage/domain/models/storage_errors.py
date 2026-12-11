"""Erreurs du stockage que les écrans savent expliquer."""

from __future__ import annotations


class StorageUnavailableError(RuntimeError):
    """La base ne répond pas (projet en pause, réseau coupé, mot de passe changé) ou son adresse est invalide.

    Le message ne contient jamais le mot de passe ni le contenu d'une note : il peut s'afficher tel quel.
    """
