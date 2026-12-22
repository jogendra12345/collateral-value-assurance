"""Environment and demo-only feature check at startup (OPS-1, SEC-88; PLT-017).

Pure: the caller reads APP_ENV and the feature switches and passes them in.
"""

from collections.abc import Mapping

ENVIRONMENTS = ("dev", "test", "demo", "production")
# Demo-only features register here when they are built (for example the demo seed
# users, CVA-SPEC §4). None exists yet.
DEMO_ONLY_FEATURES: tuple[str, ...] = ()


class StartupRefused(Exception):
    """The process must not start; the message says why (never a secret)."""


def check_startup(app_env: str | None, demo_features: Mapping[str, bool]) -> str:
    """The environment, or StartupRefused if it is unknown or a demo-only feature
    is switched on outside `demo`."""
    if app_env not in ENVIRONMENTS:
        raise StartupRefused(
            f"APP_ENV must be one of {', '.join(ENVIRONMENTS)}; got {app_env!r}"
        )
    enabled = sorted(name for name, on in demo_features.items() if on)
    if enabled and app_env != "demo":
        raise StartupRefused(
            f"demo-only feature(s) {', '.join(enabled)} switched on with "
            f"APP_ENV={app_env}; they run only with APP_ENV=demo"
        )
    return app_env
