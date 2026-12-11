"""Ligne de commande de Mental Flow (côté utilisateur).

Chaque commande passe par le service du journal, construit une seule fois dans initializer.py,
et se termine par le rappel de prévention.
"""

from __future__ import annotations

import math
import os
import subprocess
import sys
import tomllib
from datetime import date, datetime
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from mentalflow.backup.domain.models.backup_model import BackupError, CopySummary
from mentalflow.importers.domain.interfaces.base_importer import ImportFormatError
from mentalflow.initializer import AppContext, get_app_context
from mentalflow.shared.config.config import PROJECT_ROOT
from mentalflow.shared.domain.models.mood_model import ContextMessage, MessageLevel
from mentalflow.storage.domain.models.storage_errors import StorageUnavailableError

DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y"]
MAX_WARNINGS = 15
DATA_DIR = PROJECT_ROOT / "data"
WEEKDAYS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
ONLINE = "en-ligne"  # raccourci : l'adresse MENTALFLOW_DATABASE_URL de .streamlit/secrets.toml (non versionné)
SECRETS_FILE = PROJECT_ROOT / ".streamlit" / "secrets.toml"
PASSPHRASE_ENV = "MENTALFLOW_BACKUP_PASSPHRASE"

app = typer.Typer(
    name="mentalflow",
    help=(
        "Mental Flow : ton journal d'humeur. Il ne remplace pas un suivi par un professionnel. "
        "Urgence : 15 ou 112. Idées suicidaires : 3114 (24 h/24, gratuit)."
    ),
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_show_locals=False,  # ne jamais afficher le contenu des notes dans une erreur
)
console = Console(highlight=False)

SettingsOption = Annotated[
    Path | None,
    typer.Option(
        "--settings", exists=True, dir_okay=False, help="Fichier de réglages (par défaut settings/settings.yaml)."
    ),
]
StartOption = Annotated[
    datetime | None, typer.Option("--debut", formats=DATE_FORMATS, help="Premier jour (AAAA-MM-JJ ou JJ/MM/AAAA).")
]
EndOption = Annotated[
    datetime | None, typer.Option("--fin", formats=DATE_FORMATS, help="Dernier jour (AAAA-MM-JJ ou JJ/MM/AAAA).")
]
SimulationOption = Annotated[bool, typer.Option("--simulation", help="Utiliser le compte des données fictives.")]


# ---------- outils d'affichage ----------
def _say(text: str = "", style: str | None = None) -> None:
    console.print(text, style=style, markup=False)


def _fr(value: float | None, digits: int = 1) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "–"
    return f"{value:.{digits}f}".replace(".", ",")


def _day(value: date | None) -> str:
    return f"{WEEKDAYS[value.weekday()]} {value:%d/%m/%Y}" if value else "–"


def _as_date(value: datetime | None) -> date | None:
    return value.date() if value else None


def _context(ctx: typer.Context) -> AppContext:
    return get_app_context(ctx.obj)


def _messages(messages: list[ContextMessage]) -> None:
    for message in messages:
        _say("")
        _say(message.text, "bold" if message.level is MessageLevel.SUPPORT else None)


def _stale_warning(app_ctx: AppContext, stale: bool) -> None:
    if stale:
        info = app_ctx.journal.prevention_info()
        _say(
            f"Les numéros d'aide n'ont pas été revérifiés depuis le {info.last_verified:%d/%m/%Y} : "
            "vérifie-les sur santé.fr, puis mets à jour settings/helplines.yaml.",
            "yellow",
        )


def _footer(app_ctx: AppContext) -> None:
    _say("")
    _say(app_ctx.journal.prevention_info().footer, "dim")


def _helplines(app_ctx: AppContext) -> None:
    info = app_ctx.journal.prevention_info()
    table = Table(title="Besoin d'aide ?", title_justify="left", show_lines=False)
    for column in ("Qui", "Numéro", "Pour quoi", "Quand"):
        table.add_column(column, overflow="fold")
    for helpline in info.helplines:
        table.add_row(helpline.name, helpline.number, helpline.description, helpline.hours)
    console.print(table)
    _say(f"Numéros vérifiés le {info.last_verified:%d/%m/%Y} ({info.source}).", "dim")


# ---------- commandes ----------
@app.callback()
def _main(ctx: typer.Context, settings: SettingsOption = None) -> None:
    ctx.obj = settings


@app.command("init")
def init_command(ctx: typer.Context) -> None:
    """Crée la base locale et rappelle ce que Mental Flow est, et n'est pas."""
    app_ctx = _context(ctx)
    user = app_ctx.journal.initialize()
    _say(f"Base prête, compte « {user.name} ».", "green")
    _say("")
    _say(app_ctx.journal.onboarding_text())
    _say("")
    _helplines(app_ctx)
    _say("")
    _say("Prochaine étape : remplis le tableur (templates/), puis lance « mentalflow importer ton-fichier.xlsx ».")


@app.command("importer")
def import_command(
    ctx: typer.Context,
    fichier: Annotated[
        Path, typer.Argument(exists=True, dir_okay=False, readable=True, help="Ton tableur .xlsx (modèle v2).")
    ],
) -> None:
    """Importe ton tableur. Il reste la source de vérité : un nouvel import remplace le précédent."""
    app_ctx = _context(ctx)
    try:
        summary = app_ctx.journal.import_file(fichier)
    except ImportFormatError as error:
        _say(f"Import impossible : {error}", "red")
        _footer(app_ctx)
        raise typer.Exit(code=1) from None
    period = (
        f"du {summary.first_day:%d/%m/%Y} au {summary.last_day:%d/%m/%Y}" if summary.first_day else "aucun jour noté"
    )
    _say(
        f"{summary.n_entries} notes importées sur {summary.n_noted_days} jours ({period}), "
        f"{summary.n_questionnaires} WHO-5.",
        "green",
    )
    if summary.personal_criteria:
        _say("Critères personnels reconnus : " + ", ".join(summary.personal_criteria) + ".")
    if summary.warnings:
        _say(f"{len(summary.warnings)} remarque(s) sur le fichier :", "yellow")
        for warning in summary.warnings[:MAX_WARNINGS]:
            _say(f"  - {warning}")
        if len(summary.warnings) > MAX_WARNINGS:
            _say(f"  ... et {len(summary.warnings) - MAX_WARNINGS} autre(s).")
    _say("Prochaine étape : « mentalflow rapport ».")
    _footer(app_ctx)


@app.command("rapport")
def report_command(
    ctx: typer.Context,
    sortie: Annotated[
        Path | None,
        typer.Option("--sortie", dir_okay=False, help="Fichier HTML à écrire (par défaut data/rapport.html)."),
    ] = None,
    debut: StartOption = None,
    fin: EndOption = None,
    simulation: SimulationOption = False,
    ouvrir: Annotated[bool, typer.Option("--ouvrir", help="Ouvrir le rapport dans le navigateur.")] = False,
) -> None:
    """Écrit le rapport HTML : graphiques, tableau des jours et numéros d'aide."""
    app_ctx = _context(ctx)
    output = sortie or DATA_DIR / ("rapport-simulation.html" if simulation else "rapport.html")
    user = app_ctx.journal.account(simulation)
    summary = app_ctx.journal.build_report(user, output, _as_date(debut), _as_date(fin))
    _say(f"Rapport écrit : {summary.path}", "green")
    _say(f"{summary.n_entries} notes, {summary.n_noted_days} jours notés.")
    _messages(summary.messages)
    _stale_warning(app_ctx, summary.helplines_stale)
    if ouvrir:
        typer.launch(str(summary.path))
    _footer(app_ctx)


@app.command("exporter")
def export_command(
    ctx: typer.Context,
    dossier: Annotated[
        Path | None, typer.Option("--dossier", file_okay=False, help="Dossier des CSV (par défaut data/export).")
    ] = None,
    debut: StartOption = None,
    fin: EndOption = None,
    simulation: SimulationOption = False,
) -> None:
    """Exporte en CSV : tes notes (mêmes colonnes que le tableur), les chiffres du jour et les WHO-5."""
    app_ctx = _context(ctx)
    user = app_ctx.journal.account(simulation)
    summary = app_ctx.journal.export(user, dossier or DATA_DIR / "export", _as_date(debut), _as_date(fin))
    _say(f"{summary.n_notes} notes, {summary.n_days} jours notés, {summary.n_who5} WHO-5 exportés :", "green")
    for file in summary.files:
        _say(f"  {file}")
    _say(
        "Ces fichiers contiennent tes notes personnelles : garde-les pour toi, ou partage-les en connaissance de cause."
    )
    _footer(app_ctx)


@app.command("simuler")
def simulate_command(
    ctx: typer.Context,
    jours: Annotated[
        int | None, typer.Option("--jours", min=1, max=3650, help="Nombre de jours (par défaut : réglages).")
    ] = None,
    graine: Annotated[
        int | None, typer.Option("--graine", help="Graine du hasard, pour retrouver les mêmes données.")
    ] = None,
) -> None:
    """Crée des données fictives dans un compte à part, pour tester les graphiques sans toucher à tes notes."""
    app_ctx = _context(ctx)
    summary = app_ctx.journal.simulate(jours, graine)
    _say(
        f"{summary.n_entries} notes fictives sur {summary.n_noted_days} jours, {summary.n_questionnaires} WHO-5, "
        f"dans le compte « {summary.user_name} ».",
        "green",
    )
    _say("Rapport : « mentalflow rapport --simulation ».")
    _footer(app_ctx)


@app.command("resume")
def digest_command(
    ctx: typer.Context,
    jours: Annotated[int, typer.Option("--jours", min=1, max=366, help="Nombre de jours affichés.")] = 14,
    simulation: SimulationOption = False,
) -> None:
    """Affiche tes derniers jours dans le terminal."""
    app_ctx = _context(ctx)
    digest = app_ctx.journal.digest(app_ctx.journal.account(simulation), jours)
    table = Table(title=f"Les {jours} derniers jours · {digest.user_name}", title_justify="left")
    for column in ("Jour", "Notes", "Bonheur moyen", "Plus bas", "Plus haut", "Énergie moyenne"):
        table.add_column(column, justify="left" if column == "Jour" else "right", no_wrap=column == "Jour")
    for line in digest.days:
        s = line.summary
        if s is None:
            table.add_row(_day(line.local_date), "0", "aucune note", "", "", "", style="dim")
        else:
            table.add_row(
                _day(line.local_date),
                str(s.n_notes),
                _fr(s.mood_mean),
                str(s.mood_min),
                str(s.mood_max),
                _fr(s.energy_mean),
            )
    console.print(table)
    _say("Ces chiffres décrivent les moments que tu as choisi de noter, pas toute ta journée.", "dim")
    _messages(digest.messages)
    _stale_warning(app_ctx, digest.helplines_stale)
    _footer(app_ctx)


WEB_APP = Path(__file__).parent / "web" / "app.py"


@app.command("appli")
def web_command(
    ctx: typer.Context,
    port: Annotated[int, typer.Option("--port", min=1024, max=65535, help="Port local de l'appli.")] = 8501,
    navigateur: Annotated[
        bool, typer.Option("--navigateur/--sans-navigateur", help="Ouvrir l'appli dans le navigateur.")
    ] = True,
) -> None:
    """Lance l'appli dans ton navigateur (sur cet ordinateur seulement). Ctrl+C pour l'arrêter."""
    app_ctx = _context(ctx)
    app_ctx.journal.initialize()
    env = os.environ.copy()
    if ctx.obj:
        env["MENTALFLOW_SETTINGS"] = str(Path(ctx.obj).resolve())
    command = [
        sys.executable, "-m", "streamlit", "run", str(WEB_APP),
        "--server.port", str(port),
        "--server.address", "localhost",  # l'appli n'est pas visible des autres appareils du réseau
        "--server.headless", "false" if navigateur else "true",
        "--browser.gatherUsageStats", "false",
    ]  # fmt: skip
    _say(f"Mental Flow démarre : http://localhost:{port} (Ctrl+C pour arrêter).", "green")
    _footer(app_ctx)
    raise typer.Exit(code=subprocess.call(command, cwd=PROJECT_ROOT, env=env))


# ---------- base en ligne : copies et sauvegardes ----------

DatabaseOption = Annotated[
    str | None,
    typer.Option(
        help=(
            f"Une base : « {ONLINE} » (l'adresse de .streamlit/secrets.toml), un fichier .db, "
            "ou une adresse postgresql://... Par défaut : la base de l'appli (.env)."
        ),
        show_default=False,
    ),
]


RestoreTargetOption = Annotated[
    str | None,
    typer.Option(
        "--vers",
        help=(
            f"Où remettre les notes : « {ONLINE} », un fichier .db ou une adresse postgresql://... "
            "Sans --vers, la sauvegarde déchiffrée est écrite à côté d'elle (fichier .db)."
        ),
        show_default=False,
    ),
]


def _database(value: str | None) -> str | None:
    """None = la base de l'appli ; « en-ligne » = l'adresse gardée dans .streamlit/secrets.toml ; un fichier .db."""
    if value is None:
        return None
    value = value.strip()
    if value.lower() == ONLINE:
        if not SECRETS_FILE.is_file():
            raise BackupError(
                f"« {ONLINE} » lit l'adresse de la base dans {SECRETS_FILE.relative_to(PROJECT_ROOT)}, introuvable. "
                "Copie .streamlit/secrets.toml.example sous ce nom et colle l'adresse de Supabase."
            )
        url = tomllib.loads(SECRETS_FILE.read_text(encoding="utf-8")).get("MENTALFLOW_DATABASE_URL", "")
        if not url:
            raise BackupError(f"MENTALFLOW_DATABASE_URL manque dans {SECRETS_FILE.relative_to(PROJECT_ROOT)}.")
        return str(url)
    if "://" not in value:  # un chemin de fichier SQLite
        return f"sqlite:///{Path(value).expanduser().resolve()}"
    return value


def _passphrase(confirm: bool) -> str:
    """Phrase de passe : variable MENTALFLOW_BACKUP_PASSPHRASE (tâche GitHub), sinon demandée sans l'afficher."""
    given = os.environ.get(PASSPHRASE_ENV, "")
    if given:
        return given
    return typer.prompt("Phrase de passe de la sauvegarde", hide_input=True, confirmation_prompt=confirm)


def _copied(summary: CopySummary, verb: str) -> None:
    total = sum(summary.rows.values())
    _say(
        f"{verb} : {summary.users} compte(s), {summary.notes} note(s), {total} ligne(s) en tout.",
        "green",
    )
    _say(f"  de   {summary.source}", "dim")
    _say(f"  vers {summary.target}", "dim")


def _fail(error: Exception) -> typer.Exit:
    _say(str(error), "red")
    return typer.Exit(code=1)


@app.command("copier-base")
def copy_command(
    ctx: typer.Context,
    vers: DatabaseOption = None,
    depuis: DatabaseOption = None,
    remplacer: Annotated[bool, typer.Option("--remplacer", help="Vider la base cible avant la copie.")] = False,
) -> None:
    """Copie toute une base dans une autre (par exemple tes notes locales vers la base en ligne)."""
    app_ctx = _context(ctx)
    if vers is None and depuis is None:
        raise _fail(BackupError(f"Indique au moins --vers (par exemple --vers {ONLINE}) ou --depuis."))
    try:
        summary = app_ctx.backup.copy(_database(depuis), _database(vers), replace=remplacer)
    except (BackupError, StorageUnavailableError) as error:
        raise _fail(error) from None
    _copied(summary, "Copie faite")
    if app_ctx.repository.is_remote() or (vers and vers.lower() == ONLINE):
        _say("L'appli en ligne verra ces notes dans 5 minutes au plus (ou tout de suite après « Reboot app »).")
    _footer(app_ctx)


@app.command("sauvegarder")
def backup_command(
    ctx: typer.Context,
    depuis: DatabaseOption = None,
    dossier: Annotated[
        Path | None, typer.Option("--dossier", file_okay=False, help="Dossier des sauvegardes (data/sauvegardes).")
    ] = None,
    chiffrer: Annotated[
        bool, typer.Option("--chiffrer", help=f"Chiffrer avec une phrase de passe ({PASSPHRASE_ENV} ou demandée).")
    ] = False,
    discret: Annotated[
        bool, typer.Option("--discret", help="N'affiche pas le nombre de notes (journal public d'une tâche GitHub).")
    ] = False,
) -> None:
    """Sauvegarde datée de la base : un fichier SQLite, chiffré si tu le demandes."""
    app_ctx = _context(ctx)
    try:
        passphrase = _passphrase(confirm=True) if chiffrer else None
        result = app_ctx.backup.backup(_database(depuis), dossier, passphrase)
    except (BackupError, StorageUnavailableError) as error:
        raise _fail(error) from None
    if discret:
        _say("Sauvegarde faite.", "green")
    else:
        _copied(result.copy_summary, "Sauvegarde faite")
    _say(f"Fichier : {result.path} ({result.size_bytes / 1024:.0f} Ko{', chiffré' if result.encrypted else ''}).")
    if result.encrypted:
        _say("Sans la phrase de passe, ce fichier est illisible : garde-la dans un gestionnaire de mots de passe.")
    _footer(app_ctx)


@app.command("restaurer")
def restore_command(
    ctx: typer.Context,
    fichier: Annotated[Path, typer.Argument(exists=True, dir_okay=False, help="La sauvegarde (.db ou .db.chiffre).")],
    vers: RestoreTargetOption = None,
    remplacer: Annotated[
        bool, typer.Option("--remplacer", help="Écraser la cible si elle contient des notes.")
    ] = False,
) -> None:
    """Déchiffre une sauvegarde (fichier .db à côté), ou la remet dans une base avec --vers."""
    app_ctx = _context(ctx)
    try:
        encrypted = fichier.read_bytes()[:32].startswith(b"MENTALFLOW-SAUVEGARDE")
        passphrase = _passphrase(confirm=False) if encrypted else None
        summary = app_ctx.backup.restore(fichier, passphrase, _database(vers), replace=remplacer)
    except (BackupError, StorageUnavailableError) as error:
        raise _fail(error) from None
    _copied(summary, "Restauration faite")
    _footer(app_ctx)


@app.command("aide")
def help_command(ctx: typer.Context) -> None:
    """Numéros d'aide. Mental Flow ne remplace pas un professionnel."""
    app_ctx = _context(ctx)
    _say(app_ctx.journal.onboarding_text())
    _say("")
    _helplines(app_ctx)
