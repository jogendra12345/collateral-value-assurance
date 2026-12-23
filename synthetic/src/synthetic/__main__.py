"""Command line: python -m synthetic --config FOLDER --out FOLDER"""

import argparse
import os
import sys
import time
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from synthetic.bank_settings import Settings, load_settings
from synthetic.generate import Render, RulesBroken, make_dataset, render_pdfs, save
from synthetic.settings import SettingsError


def with_seed(settings: Settings, text: str | None) -> Settings:
    """CVA_SEED replaces the configured seed (SYN-001)."""
    if not text:
        return settings
    if not (text.isascii() and text.isdigit()):
        raise SettingsError("CVA_SEED is not a whole number")
    market = settings.market.model_copy(update={"seed": int(text)})
    return replace(settings, market=market)


def main(arguments: Sequence[str] | None = None, render: Render = render_pdfs) -> int:
    parser = argparse.ArgumentParser(prog="synthetic")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args(arguments)
    started = time.monotonic()
    try:
        settings = with_seed(load_settings(options.config), os.environ.get("CVA_SEED"))
        data = make_dataset(settings)
        save(data, settings, options.config, options.out, render)
    except (SettingsError, RulesBroken) as error:
        print(f"Nothing was saved.\n{error}", file=sys.stderr)
        return 1
    seconds = time.monotonic() - started
    print(f"Saved {len(data.bulletins)} bulletins in {options.out} ({seconds:.0f} s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
