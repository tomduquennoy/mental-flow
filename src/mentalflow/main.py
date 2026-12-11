"""Point d'entrée : la commande `mentalflow` (installée par pyproject.toml) ou `python -m mentalflow`."""

from __future__ import annotations

from mentalflow.user_side.cli import app


def main() -> None:
    app()


if __name__ == "__main__":
    main()
