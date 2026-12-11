"""Connexion SQLAlchemy : un fichier SQLite sur l'ordinateur, ou une base Postgres en ligne (Supabase en phase 3).

Le reste du code ne voit pas la différence. Ce fichier règle seulement ce qui change d'une base à l'autre :
l'adresse copiée depuis le tableau de bord, le chiffrement de la connexion et la gestion des connexions.
"""

from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL, Engine, ExceptionContext, make_url
from sqlalchemy.exc import ArgumentError, InterfaceError, OperationalError

from mentalflow.storage.domain.models.storage_errors import StorageUnavailableError

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
_POSTGRES_PREFIXES = ("postgres://", "postgresql://")  # adresses telles que les donnent Supabase ou Neon
_PASSWORD_EXAMPLES = frozenset({"[YOUR-PASSWORD]", "YOUR-PASSWORD", "MOT-DE-PASSE"})  # Supabase, README
_OTHER_EXAMPLES = ("REFERENCE", "SERVEUR")  # textes d'exemple du README et de .streamlit/secrets.toml.example
_COPY_FROM_SUPABASE = (
    "Copie l'adresse complète depuis Supabase (bouton Connect, partie Session pooler), remplace seulement "
    "[YOUR-PASSWORD] (crochets compris) par le mot de passe de la base, puis redémarre l'appli (« Reboot app »)."
)


def _parse(url: str) -> URL:
    url = url.strip()
    for prefix in _POSTGRES_PREFIXES:
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url.removeprefix(prefix)
            break
    try:
        parsed = make_url(url)
        if parsed.host and "@" in parsed.host:  # mot de passe avec @ non encodé : l'adresse est mal découpée
            raise ArgumentError("@ dans le nom du serveur")
    except ArgumentError:
        raise StorageUnavailableError(
            "L'adresse de la base (MENTALFLOW_DATABASE_URL) n'est pas lisible. Elle doit ressembler à "
            "postgresql://utilisateur:mot-de-passe@serveur:5432/postgres ; un mot de passe qui contient @, :, / ou # "
            "doit être encodé (%40, %3A, %2F, %23). " + _COPY_FROM_SUPABASE
        ) from None
    _check_copied_address(parsed)
    return parsed


def _check_copied_address(parsed: URL) -> None:
    """Exemple laissé tel quel ou nom de serveur abîmé : le dire avant toute connexion, sans montrer le mot de passe.

    Le nom du serveur est vérifié comme le fera la connexion (encodage « idna ») : sinon l'erreur sortirait du pilote
    sous une forme illisible (« label empty ») au lieu de l'écran d'aide de l'appli.
    """
    if parsed.get_backend_name() == "sqlite":
        return
    if parsed.password in _PASSWORD_EXAMPLES:
        raise StorageUnavailableError(
            "L'adresse de la base (MENTALFLOW_DATABASE_URL) contient encore l'exemple à la place du mot de passe. "
            + _COPY_FROM_SUPABASE
        )
    if any(example in f"{parsed.username or ''} {parsed.host or ''}" for example in _OTHER_EXAMPLES):
        raise StorageUnavailableError(
            "L'adresse de la base (MENTALFLOW_DATABASE_URL) contient encore un texte d'exemple (REFERENCE ou "
            "SERVEUR). " + _COPY_FROM_SUPABASE
        )
    host = parsed.host or ""
    try:
        host.encode("idna")
    except UnicodeError:
        raise StorageUnavailableError(
            f"Le nom du serveur de la base (MENTALFLOW_DATABASE_URL), « {host} », n'est pas valide. "
            + _COPY_FROM_SUPABASE
        ) from None


def is_postgres(url: str) -> bool:
    return _parse(url).get_backend_name() == "postgresql"


def is_remote(url: str) -> bool:
    """Base sur un autre ordinateur (en ligne), par opposition à un fichier ou un serveur local."""
    parsed = _parse(url)
    return parsed.get_backend_name() != "sqlite" and bool(parsed.host) and parsed.host not in LOCAL_HOSTS


def normalize_database_url(url: str) -> str:
    """Adresse utilisable par SQLAlchemy : pilote psycopg 3, et connexion chiffrée vers un serveur distant.

    `sslmode=require` refuse toute connexion non chiffrée (recommandation de Supabase) ; une adresse qui précise déjà
    son sslmode est laissée telle quelle.
    """
    parsed = _parse(url)
    if is_remote(url) and parsed.get_backend_name() == "postgresql" and "sslmode" not in parsed.query:
        parsed = parsed.update_query_dict({"sslmode": "require"})
    return parsed.render_as_string(hide_password=False)


def describe_database(url: str) -> str:
    """Où sont les notes, en une ligne, sans jamais le mot de passe (écran Réglages, terminal, journaux GitHub)."""
    parsed = _parse(url)
    if parsed.get_backend_name() == "sqlite":
        return f"fichier SQLite {parsed.database or '(en mémoire)'}"
    return f"base Postgres « {parsed.database or 'postgres'} » sur {parsed.host or 'cet ordinateur'}"


def make_engine(url: str, echo: bool = False) -> Engine:
    """Moteur SQLAlchemy adapté à la base.

    Postgres : peu de connexions (les offres gratuites en limitent le nombre), vérifiées avant usage (une connexion
    coupée pendant une veille est refaite sans erreur), et sans requêtes préparées, que le pooler de Supabase en mode
    transaction ne gère pas.
    """
    url = normalize_database_url(url)
    if not is_postgres(url):
        return create_engine(url, echo=echo)
    engine = create_engine(
        url,
        echo=echo,
        pool_size=2,
        max_overflow=3,
        pool_pre_ping=True,
        pool_recycle=600,
        connect_args={"prepare_threshold": None, "connect_timeout": 15, "application_name": "mentalflow"},
    )
    event.listen(engine, "handle_error", _explain_connection_error)
    return engine


def _explain_connection_error(context: ExceptionContext) -> None:
    """Une base injoignable devient StorageUnavailableError, que l'appli explique au lieu d'afficher une trace.

    Seule la première ligne du message du pilote est gardée : jamais la requête ni ses paramètres (texte des notes).
    """
    if context.is_pre_ping:  # la vérification avant usage refait la connexion elle-même
        return
    error = context.sqlalchemy_exception
    if not (context.is_disconnect or isinstance(error, OperationalError | InterfaceError)):
        return
    lines = str(context.original_exception).strip().splitlines()
    detail = lines[0] if lines else type(context.original_exception).__name__
    raise StorageUnavailableError(f"La base de données ne répond pas ({detail}).") from context.original_exception
