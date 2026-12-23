"""Start the API: the startup check, then uvicorn (OPS-1, SEC-88; PLT-017).

Configuration comes from the environment: APP_ENV, CVA_SECRETS_DIR (the folder of
the secret files), CVA_REQUIRED_SECRETS (their names, comma-separated),
CVA_DATABASE_URL (no password in it) and CVA_DATABASE_PASSWORD_SECRET (the name of
its secret file). No secret value is read from the environment.
"""

import os
import sys
from pathlib import Path

import uvicorn

from cva.application.environment import (
    DEMO_ONLY_FEATURES,
    StartupRefused,
    check_startup,
)
from cva.interfaces.http.app import create_app
from cva.interfaces.platform.wiring import database_probe

SETTINGS = (
    "CVA_SECRETS_DIR",
    "CVA_REQUIRED_SECRETS",
    "CVA_DATABASE_URL",
    "CVA_DATABASE_PASSWORD_SECRET",
)


def main() -> int:
    try:
        check_startup(
            os.environ.get("APP_ENV"), dict.fromkeys(DEMO_ONLY_FEATURES, False)
        )
        settings = {name: os.environ.get(name, "") for name in SETTINGS}
        required = [n for n in settings["CVA_REQUIRED_SECRETS"].split(",") if n]
        if not all(settings.values()) or not required:
            raise StartupRefused(f"{', '.join(SETTINGS)} must be set")
    except StartupRefused as refused:
        print(f"startup refused: {refused}", flush=True)
        return 1
    app = create_app(
        secrets_dir=Path(settings["CVA_SECRETS_DIR"]),
        required=required,
        database_ready=database_probe(settings),
    )
    # Inside the container only; host ports are set by Compose (PLT-018).
    uvicorn.run(app, host="0.0.0.0", port=8000)
    return 0


if __name__ == "__main__":
    sys.exit(main())
