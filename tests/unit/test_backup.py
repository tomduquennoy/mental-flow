"""Phase 3 : copies entre bases, sauvegardes datées et chiffrées, restauration, commandes."""

from __future__ import annotations

import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from mentalflow.backup.domain.models.backup_model import BackupConfig, BackupError
from mentalflow.backup.server_side import backup_cipher
from mentalflow.backup.server_side.sqlalchemy_backup_service import SqlAlchemyBackupService, sqlite_url
from mentalflow.initializer import AppContext
from mentalflow.user_side.cli import app
from tests.conftest import POSTGRES_ENV

PASSPHRASE = "cheval agrafe batterie correct"
TABLES = ["users", "entries", "entry_values", "entry_emotions", "questionnaire_responses"]


@pytest.fixture
def filled(app_context: AppContext) -> AppContext:
    """Base de l'appli avec des données fictives (notes, critères, émotions, WHO-5)."""
    app_context.journal.simulate(days=30, seed=7)
    return app_context


def _rows(url: str) -> dict[str, list[tuple]]:
    """Contenu de quelques tables d'un fichier SQLite, trié, pour comparer deux copies."""
    connection = sqlite3.connect(url.removeprefix("sqlite:///"))
    try:
        return {t: sorted(connection.execute(f"SELECT * FROM {t}").fetchall(), key=repr) for t in TABLES}
    finally:
        connection.close()


def _service(app_context: AppContext, clock: datetime | None = None) -> SqlAlchemyBackupService:
    moment = clock or datetime(2026, 12, 11, 3, 17, tzinfo=UTC)
    return SqlAlchemyBackupService(
        BackupConfig(scrypt_log2_n=10), app_context.storage_config.database_url, clock=lambda: moment
    )


def test_copy_is_complete_and_refuses_to_overwrite(filled: AppContext, tmp_path: Path) -> None:
    service = _service(filled)
    target = sqlite_url(tmp_path / "copie.db")
    summary = service.copy(None, target)
    notes = filled.repository.count_entries(filled.journal.account(simulation=True).id)
    assert summary.notes == notes > 0 and summary.users == 2
    with pytest.raises(BackupError, match="contient déjà"):
        service.copy(None, target)
    assert service.copy(None, target, replace=True).notes == notes
    with pytest.raises(BackupError, match="même base"):
        service.copy(None, filled.storage_config.database_url)


def test_copy_into_a_database_the_app_already_opened(
    filled: AppContext, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Appli en ligne ouverte avant la copie : compte créé, aucune note. Refus clair, puis --remplacer sans perte."""
    target = sqlite_url(tmp_path / "en-ligne.db")
    monkeypatch.setenv("MENTALFLOW_DATABASE_URL", target)
    online = AppContext.build()
    online.journal.account()  # ce que fait l'appli à sa première ouverture
    online.repository.close()

    service = _service(filled)
    with pytest.raises(BackupError, match="aucune note ne sera perdue"):
        service.copy(None, target)
    summary = service.copy(None, target, replace=True)
    assert summary.notes == filled.repository.count_entries(filled.journal.account(simulation=True).id) > 0
    connection = sqlite3.connect(target.removeprefix("sqlite:///"))
    try:
        assert connection.execute("SELECT count(*) FROM users WHERE name = 'moi'").fetchone() == (1,)
    finally:
        connection.close()


def test_copy_of_an_unused_database_is_refused(app_context: AppContext, tmp_path: Path) -> None:
    empty = tmp_path / "vide.db"
    sqlite3.connect(empty).close()
    with pytest.raises(BackupError, match="n'a jamais servi"):
        _service(app_context).copy(sqlite_url(empty), sqlite_url(tmp_path / "cible.db"))


def test_encrypted_backup_round_trip(filled: AppContext, tmp_path: Path) -> None:
    service = _service(filled)
    plain = service.backup(folder=tmp_path / "clair")
    result = service.backup(folder=tmp_path, passphrase=PASSPHRASE)
    assert result.encrypted and result.path.name == "mentalflow-2026-12-11-031700.db.chiffre"
    blob = result.path.read_bytes()
    assert not blob.startswith(b"SQLite") and b"simulation" not in blob  # rien de lisible
    with pytest.raises(BackupError, match="incorrecte"):
        service.restore(result.path, "une autre phrase de passe")
    restored = service.restore(result.path, PASSPHRASE)
    assert restored.notes == result.copy_summary.notes
    assert _rows(sqlite_url(tmp_path / "mentalflow-2026-12-11-031700.db")) == _rows(sqlite_url(plain.path))


def test_damaged_or_weak_backups_are_refused(filled: AppContext, tmp_path: Path) -> None:
    service = _service(filled)
    with pytest.raises(BackupError, match="trop courte"):
        service.backup(folder=tmp_path, passphrase="court")
    result = service.backup(folder=tmp_path, passphrase=PASSPHRASE)
    damaged = bytearray(result.path.read_bytes())
    damaged[-10] ^= 0xFF
    result.path.write_bytes(bytes(damaged))
    with pytest.raises(BackupError, match="abîmé"):
        service.restore(result.path, PASSPHRASE)
    with pytest.raises(BackupError, match="pas une sauvegarde"):
        backup_cipher.decrypt(b"autre chose", PASSPHRASE)


def test_backups_never_overwrite_each_other(filled: AppContext, tmp_path: Path) -> None:
    service = _service(filled)  # même horloge : même seconde
    first, second = service.backup(folder=tmp_path), service.backup(folder=tmp_path)
    assert first.path != second.path and first.path.exists() and second.path.exists()


def test_restore_into_another_database(filled: AppContext, tmp_path: Path) -> None:
    service = _service(filled)
    result = service.backup(folder=tmp_path, passphrase=PASSPHRASE)
    target = sqlite_url(tmp_path / "remise.db")
    assert service.restore(result.path, PASSPHRASE, target).notes == result.copy_summary.notes
    with pytest.raises(BackupError, match="indique où"):
        service.restore(tmp_path / "remise.db")


@pytest.mark.skipif(not os.environ.get(POSTGRES_ENV), reason="Postgres de test non configuré")
def test_local_notes_go_online_and_come_back_identical(tmp_path: Path, monkeypatch, database_url: str) -> None:
    """SQLite -> Postgres -> sauvegarde chiffrée -> SQLite : mêmes lignes, mêmes instants (fuseaux compris)."""
    from mentalflow.initializer import get_app_context, reset_app_context

    local = sqlite_url(tmp_path / "local.db")
    monkeypatch.setenv("MENTALFLOW_DATABASE_URL", local)
    reset_app_context()
    context = get_app_context()
    context.journal.simulate(days=20, seed=3)
    service = SqlAlchemyBackupService(BackupConfig(scrypt_log2_n=10), local)
    assert service.copy(None, database_url).notes > 0
    result = service.backup(source_url=database_url, folder=tmp_path / "s", passphrase=PASSPHRASE)
    service.restore(result.path, PASSPHRASE)
    restored = result.path.with_name(result.path.name.removesuffix(".chiffre"))
    assert _rows(sqlite_url(restored)) == _rows(local)
    reset_app_context()


# ---------- commandes ----------
def test_backup_commands(filled: AppContext, tmp_path: Path, monkeypatch) -> None:
    import mentalflow.user_side.cli as cli

    runner = CliRunner()
    result = runner.invoke(app, ["copier-base"])
    assert result.exit_code == 1 and "--vers" in result.output

    target = tmp_path / "copie.db"
    result = runner.invoke(app, ["copier-base", "--vers", str(target)])
    assert result.exit_code == 0, result.output
    assert "Copie faite" in result.output and "3114" in result.output  # rappel de prévention
    result = runner.invoke(app, ["copier-base", "--vers", str(target)])
    assert result.exit_code == 1 and "--remplacer" in result.output

    monkeypatch.setenv(cli.PASSPHRASE_ENV, PASSPHRASE)
    result = runner.invoke(app, ["sauvegarder", "--chiffrer", "--dossier", str(tmp_path / "s")])
    assert result.exit_code == 0, result.output
    (saved,) = (tmp_path / "s").glob("*.chiffre")
    result = runner.invoke(app, ["restaurer", str(saved)])
    assert result.exit_code == 0, result.output
    assert saved.with_name(saved.name.removesuffix(".chiffre")).exists()


def test_online_shortcut_reads_the_local_secrets_file(filled: AppContext, tmp_path: Path, monkeypatch) -> None:
    import mentalflow.user_side.cli as cli

    secrets = tmp_path / "secrets.toml"
    monkeypatch.setattr(cli, "SECRETS_FILE", secrets)
    monkeypatch.setattr(cli, "PROJECT_ROOT", tmp_path)
    result = CliRunner().invoke(app, ["copier-base", "--vers", "en-ligne"])
    assert result.exit_code == 1 and "secrets.toml" in result.output
    online = tmp_path / "en-ligne.db"
    secrets.write_text(f'MENTALFLOW_DATABASE_URL = "sqlite:///{online}"\n', encoding="utf-8")
    result = CliRunner().invoke(app, ["copier-base", "--vers", "en-ligne"])
    assert result.exit_code == 0, result.output
    assert online.exists()


def test_command_line_shows_the_message_not_a_trace(monkeypatch, capsys) -> None:
    from mentalflow import main as entry_point
    from mentalflow.initializer import reset_app_context

    bad = "postgresql://postgres.abcd:Zebre42Lune@aws-....pooler.supabase.com:5432/postgres"
    monkeypatch.setenv("MENTALFLOW_DATABASE_URL", bad)
    monkeypatch.setattr("sys.argv", ["mentalflow", "init"])
    reset_app_context()
    with pytest.raises(SystemExit) as stopped:
        entry_point.main()
    reset_app_context()
    assert stopped.value.code == 1
    err = capsys.readouterr().err
    assert "n'est pas valide" in err and "3114" in err and "Traceback" not in err and "Zebre42Lune" not in err
