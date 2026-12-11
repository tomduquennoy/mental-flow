"""Sauvegardes et copies de la base : configuration et comptes rendus."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

from mentalflow.shared.config.config import DEFAULT_SETTINGS_PATH, Config


class BackupConfig(Config):
    folder: str = "data/sauvegardes"  # relatif à la racine du projet
    file_prefix: str = "mentalflow"
    scrypt_log2_n: int = 15  # coût du calcul de la clé à partir de la phrase de passe (2^15 : environ 32 Mo, 0,1 s)

    @classmethod
    def build(cls, key: str = "backup", path: str | Path = DEFAULT_SETTINGS_PATH) -> BackupConfig:
        return cls.from_yaml(path, key)


class BackupError(ValueError):
    """Copie ou sauvegarde refusée (base cible non vide, phrase de passe fausse, fichier abîmé). Message lisible."""


class CopySummary(BaseModel):
    """Ce qui a été copié : nombre de lignes par table, et les chiffres qui parlent (comptes, notes)."""

    source: str  # description sans mot de passe
    target: str
    rows: dict[str, int]
    replaced: bool = False

    @property
    def users(self) -> int:
        return self.rows.get("users", 0)

    @property
    def notes(self) -> int:
        return self.rows.get("entries", 0)


class BackupSummary(BaseModel):
    copy_summary: CopySummary
    path: Path
    encrypted: bool
    size_bytes: int
