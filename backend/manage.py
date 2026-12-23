import argparse
from pathlib import Path
from typing import List, Optional

from alembic import command
from alembic.config import Config
from app.container import Container
from app.core.config import Settings

BACKEND_DIR = Path(__file__).resolve().parent


def alembic_config(settings: Settings) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.attributes["settings"] = settings
    return config


def migrate(settings: Settings) -> None:
    command.upgrade(alembic_config(settings), "head")


def bootstrap_admin(settings: Settings) -> None:
    container = Container(settings)
    user_id = container.identity_access.bootstrap_admin()
    print(f"Admin account '{settings.admin_account}' is ready (user_id={user_id}).")


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="DeltaScope backend management CLI")
    parser.add_argument("command", choices=["migrate", "bootstrap-admin", "setup"])
    args = parser.parse_args(argv)
    settings = Settings.from_env()
    if args.command in ("migrate", "setup"):
        migrate(settings)
        print("Database migrations applied.")
    if args.command in ("bootstrap-admin", "setup"):
        bootstrap_admin(settings)


if __name__ == "__main__":
    main()
