"""Service du journal et ligne de commande, branchés sur une base jetable."""

from datetime import UTC, date, datetime, time
from pathlib import Path

import pytest
from typer.testing import CliRunner

from mentalflow.journal.domain.models.journal_model import SIMULATION_USER_NAME
from mentalflow.journal.server_side.journal_service import NothingToImportError
from mentalflow.user_side.cli import app

D1 = date(2026, 12, 1)
ROWS = [
    {"date": D1, "heure": time(8, 0), "bonheur": 3, "energie": 4},
    {"date": D1, "heure": time(21, 0), "bonheur": 7, "energie": 6, "sommeil_qualite": 7},
    {"date": date(2026, 12, 2), "heure": time(9, 0), "bonheur": 6, "energie": 5},
]


def test_import_replaces_previous_import(app_context, write_workbook) -> None:
    journal = app_context.journal
    path = write_workbook(ROWS, who5=[[D1, 3, 3, 3, 3, 3]])
    summary = journal.import_file(path)
    assert (summary.n_entries, summary.n_noted_days, summary.n_questionnaires) == (3, 2, 1)
    journal.import_file(path)
    user = journal.initialize()
    assert len(app_context.repository.list_entries(user.id)) == 3  # pas de doublon


def test_empty_sheet_changes_nothing(app_context, write_workbook) -> None:
    journal = app_context.journal
    journal.import_file(write_workbook(ROWS))
    with pytest.raises(NothingToImportError):
        journal.import_file(write_workbook([], name="vide.xlsx"))
    assert len(app_context.repository.list_entries(journal.initialize().id)) == 3


def test_simulation_never_mixes_with_real_notes(app_context, write_workbook) -> None:
    journal = app_context.journal
    journal.import_file(write_workbook(ROWS))
    summary = journal.simulate(days=30, seed=1)
    assert summary.user_name == SIMULATION_USER_NAME and summary.n_entries > 0
    assert len(app_context.repository.list_entries(journal.initialize().id)) == 3


def test_report_digest_and_export(app_context, write_workbook, tmp_path: Path) -> None:
    journal = app_context.journal
    journal.import_file(write_workbook(ROWS))
    user = journal.account()
    report = journal.build_report(user, tmp_path / "rapport.html", end=date(2026, 12, 2))
    assert (report.n_entries, report.n_noted_days) == (3, 2)
    assert "Besoin d'aide ?" in report.path.read_text(encoding="utf-8")
    exported = journal.export(user, tmp_path / "export")
    assert (exported.n_notes, exported.n_days) == (3, 2)
    assert all(f.exists() for f in exported.files)
    digest = journal.digest(user, 5)
    assert len(digest.days) == 5 and digest.days[0].local_date > digest.days[-1].local_date


def test_today_follows_the_cutoff_hour(journal_at) -> None:
    service_at = journal_at
    assert service_at(datetime(2026, 12, 3, 2, 30, tzinfo=UTC)).today() == date(2026, 12, 2)  # 3 h 30 à Paris
    assert service_at(datetime(2026, 12, 3, 3, 30, tzinfo=UTC)).today() == date(2026, 12, 3)  # 4 h 30 à Paris


def test_command_line(app_context, write_workbook, tmp_path: Path) -> None:
    runner = CliRunner()
    footer = app_context.journal.prevention_info().footer

    def run(*args: str, code: int = 0) -> str:
        result = runner.invoke(app, list(args))
        assert result.exit_code == code, result.output
        return " ".join(result.output.split())  # le terminal coupe les lignes longues

    assert "3114" in run("init")
    assert "3114" in run("aide")
    assert "3 notes importées sur 2 jours" in run("importer", str(write_workbook(ROWS)))
    assert footer in run("rapport", "--sortie", str(tmp_path / "r.html"), "--fin", "02/12/2026")
    assert "notes fictives" in run("simuler", "--jours", "40", "--graine", "3")
    digest = run("resume", "--jours", "60", "--simulation")
    assert "Les 60 derniers jours · simulation" in digest and footer in digest
    assert "WHO-5 exportés" in run("exporter", "--simulation", "--dossier", str(tmp_path / "export"))
    bad = tmp_path / "notes.csv"
    bad.write_text("date,heure\n", encoding="utf-8")
    assert "Import impossible" in run("importer", str(bad), code=1)


def test_appli_command_starts_streamlit_on_this_computer_only(app_context, monkeypatch) -> None:
    import mentalflow.user_side.cli as cli

    calls: list[tuple[list[str], dict]] = []
    monkeypatch.setattr(cli.subprocess, "call", lambda command, **kwargs: calls.append((command, kwargs)) or 0)
    result = CliRunner().invoke(app, ["appli", "--port", "8600", "--sans-navigateur"])

    assert result.exit_code == 0, result.output
    (command, kwargs) = calls[0]
    assert command[1:4] == ["-m", "streamlit", "run"] and Path(command[4]).name == "app.py"
    assert Path(command[4]).exists()
    assert command[command.index("--server.address") + 1] == "localhost"
    assert command[command.index("--server.port") + 1] == "8600"
    assert command[command.index("--server.headless") + 1] == "true"
    assert kwargs["cwd"] == cli.PROJECT_ROOT  # .streamlit/config.toml est lu depuis la racine du projet
    assert "3114" in result.output  # rappel de prévention, comme toutes les commandes
