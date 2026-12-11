"""Copies et sauvegardes avec SQLAlchemy : SQLite et Postgres, dans les deux sens.

Les tables sont copiées telles quelles, dans l'ordre de leurs dépendances, en une seule transaction côté cible.
Les dates avec fuseau sont remises en UTC au passage : SQLite les rend sans fuseau, Postgres dans le fuseau de la
session.
"""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import DateTime, Table, func, inspect, select
from sqlalchemy.engine import Connection, make_url

from mentalflow.backup.domain.interfaces.base_backup_service import BaseBackupService
from mentalflow.backup.domain.models.backup_model import BackupConfig, BackupError, BackupSummary, CopySummary
from mentalflow.backup.server_side.backup_cipher import check_passphrase, decrypt, encrypt, is_encrypted
from mentalflow.shared.config.config import resolve_path
from mentalflow.storage.domain.models.storage_config import StorageConfig
from mentalflow.storage.server_side.sqlalchemy_engine import describe_database, make_engine, normalize_database_url
from mentalflow.storage.server_side.sqlalchemy_entry_repository import SqlAlchemyEntryRepository
from mentalflow.storage.server_side.sqlalchemy_tables import Base

ENCRYPTED_SUFFIX = ".chiffre"
_SQLITE_MAGIC = b"SQLite format 3\x00"
_BATCH = 1000


def sqlite_url(path: Path) -> str:
    return f"sqlite:///{Path(path).expanduser().resolve()}"


class SqlAlchemyBackupService(BaseBackupService):
    def __init__(self, config: BackupConfig, database_url: str, clock: Callable[[], datetime] | None = None) -> None:
        super().__init__(config, database_url)
        self._clock = clock or (lambda: datetime.now(UTC))

    def describe(self, url: str | None = None) -> str:
        return describe_database(url or self._database_url)

    # ---------- copie ----------
    def copy(self, source_url: str | None, target_url: str | None, replace: bool = False) -> CopySummary:
        source = source_url or self._database_url
        target = target_url or self._database_url
        if _same_database(source, target):
            raise BackupError("La source et la cible sont la même base : rien à copier.")
        source_engine, target_engine = make_engine(source), make_engine(target)
        try:
            with source_engine.connect() as reader:
                tables = _tables_in(reader)
                if "entries" not in tables:
                    raise BackupError(f"La base source ({describe_database(source)}) n'a jamais servi : aucune note.")
                SqlAlchemyEntryRepository(StorageConfig(database_url=target), engine=target_engine).ensure_schema()
                with target_engine.begin() as writer:
                    already = _count(writer, "entries")
                    if already and not replace:
                        raise BackupError(
                            f"La base cible ({describe_database(target)}) contient déjà {already} notes. "
                            "Rien n'a été copié. Pour l'écraser avec la source, ajoute --remplacer."
                        )
                    if not replace and any(_count(writer, t.name) for t in Base.metadata.sorted_tables):
                        raise BackupError(  # l'appli y a créé le compte et ses réglages en s'ouvrant
                            f"La base cible ({describe_database(target)}) a déjà servi mais ne contient aucune note "
                            "(l'appli y a créé ton compte en s'ouvrant). Rien n'a été copié. Ajoute --remplacer : "
                            "aucune note ne sera perdue, seuls les réglages faits dans cette base seront remplacés."
                        )
                    if replace:
                        for table in reversed(Base.metadata.sorted_tables):
                            writer.execute(table.delete())
                    rows = {
                        table.name: _copy_table(reader, writer, table) if table.name in tables else 0
                        for table in Base.metadata.sorted_tables
                    }
        finally:
            source_engine.dispose()
            target_engine.dispose()
        return CopySummary(
            source=describe_database(source), target=describe_database(target), rows=rows, replaced=replace
        )

    # ---------- sauvegarde datée ----------
    def backup(
        self, source_url: str | None = None, folder: Path | None = None, passphrase: str | None = None
    ) -> BackupSummary:
        if passphrase is not None:
            check_passphrase(passphrase)
        folder = Path(folder) if folder is not None else resolve_path(self._config.folder)
        folder.mkdir(parents=True, exist_ok=True)
        name = f"{self._config.file_prefix}-{self._clock():%Y-%m-%d-%H%M%S}.db"
        if passphrase is None:
            path = _free(folder / name)
            summary = self.copy(source_url, sqlite_url(path))
        else:
            path = _free(folder / (name + ENCRYPTED_SUFFIX))
            with tempfile.TemporaryDirectory() as scratch:
                plain = Path(scratch) / name
                summary = self.copy(source_url, sqlite_url(plain))
                path.write_bytes(encrypt(plain.read_bytes(), passphrase, self._config.scrypt_log2_n))
            summary = summary.model_copy(update={"target": f"fichier chiffré {path}"})
        return BackupSummary(
            copy_summary=summary, path=path, encrypted=passphrase is not None, size_bytes=path.stat().st_size
        )

    # ---------- restauration ----------
    def restore(
        self, backup_file: Path, passphrase: str | None = None, target_url: str | None = None, replace: bool = False
    ) -> CopySummary:
        backup_file = Path(backup_file).expanduser().resolve()
        if not backup_file.is_file():
            raise BackupError(f"Fichier introuvable : {backup_file}")
        if not is_encrypted(backup_file):
            if target_url is None:
                raise BackupError(
                    "Ce fichier est déjà une base SQLite lisible : indique où le restaurer (--vers), "
                    "ou ouvre-le directement avec MENTALFLOW_DATABASE_URL."
                )
            return self.copy(sqlite_url(backup_file), target_url, replace)
        if not passphrase:
            raise BackupError("Cette sauvegarde est chiffrée : il faut sa phrase de passe.")
        data = decrypt(backup_file.read_bytes(), passphrase)
        if not data.startswith(_SQLITE_MAGIC):
            raise BackupError("Le contenu déchiffré n'est pas une base SQLite : fichier abîmé.")
        if target_url is not None:
            with tempfile.TemporaryDirectory() as scratch:
                plain = Path(scratch) / "sauvegarde.db"
                plain.write_bytes(data)
                return self.copy(sqlite_url(plain), target_url, replace)
        output = backup_file.with_name(backup_file.name.removesuffix(ENCRYPTED_SUFFIX))
        if output == backup_file:
            output = backup_file.with_name(backup_file.name + ".db")
        if output.exists() and not replace:
            raise BackupError(f"{output.name} existe déjà à côté de la sauvegarde. Ajoute --remplacer pour l'écraser.")
        output.write_bytes(data)
        engine = make_engine(sqlite_url(output))
        try:
            with engine.connect() as reader:
                tables = _tables_in(reader)
                rows = {t.name: _count(reader, t.name) if t.name in tables else 0 for t in Base.metadata.sorted_tables}
        finally:
            engine.dispose()
        return CopySummary(
            source=str(backup_file.name), target=describe_database(sqlite_url(output)), rows=rows, replaced=replace
        )


def _tables_in(connection: Connection) -> set[str]:
    return set(inspect(connection).get_table_names())


def _count(connection: Connection, table_name: str) -> int:
    return int(connection.scalar(select(func.count()).select_from(Base.metadata.tables[table_name])) or 0)


def _copy_table(reader: Connection, writer: Connection, table: Table) -> int:
    """Copie par paquets ; seules les colonnes connues des deux côtés sont lues (base plus ancienne comprise)."""
    source_columns = {c["name"] for c in inspect(reader).get_columns(table.name)}
    columns = [c for c in table.columns if c.name in source_columns]
    aware = {c.name for c in columns if isinstance(c.type, DateTime) and c.type.timezone}
    copied = 0
    for chunk in reader.execute(select(*columns)).mappings().partitions(_BATCH):
        batch = [{k: _utc(v) if k in aware else v for k, v in row.items()} for row in chunk]
        writer.execute(table.insert(), batch)
        copied += len(batch)
    return copied


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _same_database(first: str, second: str) -> bool:
    a, b = make_url(normalize_database_url(first)), make_url(normalize_database_url(second))
    if a.get_backend_name() != b.get_backend_name():
        return False
    if a.get_backend_name() == "sqlite":
        return bool(a.database) and Path(a.database).resolve() == Path(b.database or "").resolve()
    return (a.host, a.port or 5432, a.database, a.username) == (b.host, b.port or 5432, b.database, b.username)


def _free(path: Path) -> Path:
    """Nom libre : jamais d'écrasement d'une sauvegarde existante."""
    candidate, n = path, 2
    while candidate.exists():
        candidate = path.with_name(f"{path.name.split('.')[0]}-{n}{''.join(path.suffixes)}")
        n += 1
    return candidate
