"""Start the API: the startup check, then uvicorn (OPS-1, SEC-88; PLT-017).

Configuration comes from the environment: APP_ENV, CVA_SECRETS_DIR (the folder of
the secret files) and CVA_REQUIRED_SECRETS (their names, comma-separated). No
secret value is read from the environment.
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


def main() -> int:
    try:
        check_startup(
            os.environ.get("APP_ENV"), dict.fromkeys(DEMO_ONLY_FEATURES, False)
        )
        secrets_dir = os.environ.get("CVA_SECRETS_DIR", "")
        required = [
            n for n in os.environ.get("CVA_REQUIRED_SECRETS", "").split(",") if n
        ]
        if not secrets_dir or not required:
            raise StartupRefused("CVA_SECRETS_DIR and CVA_REQUIRED_SECRETS must be set")
    except StartupRefused as refused:
        print(f"startup refused: {refused}", flush=True)
        return 1
    app = create_app(secrets_dir=Path(secrets_dir), required=required)
    # Inside the container only; host ports are set by Compose (PLT-018).
    uvicorn.run(app, host="0.0.0.0", port=8000)
    return 0


if __name__ == "__main__":
    sys.exit(main())
