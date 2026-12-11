"""Point d'entrée : la commande `mentalflow` (installée par pyproject.toml) ou `python -m mentalflow`."""

from __future__ import annotations

import sys

from mentalflow.storage.domain.models.storage_errors import StorageUnavailableError
from mentalflow.user_side.cli import app


def main() -> None:
    try:
        app()
    except StorageUnavailableError as error:  # base injoignable ou adresse illisible : le message suffit
        print(error, file=sys.stderr)
        print("Besoin d'aide ? Urgence : 15 ou 112. Idées suicidaires : 3114 (24 h/24, gratuit).", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
