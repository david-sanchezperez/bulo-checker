"""CLI: python3 -m bulo_checker.cli "texto o URL a verificar"."""
from __future__ import annotations

import logging
import sys

from . import config as config_module
from .pipeline import check, render_text


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print('Uso: python3 -m bulo_checker.cli "texto o URL a verificar"', file=sys.stderr)
        return 1

    raw_input = " ".join(argv)
    cfg = config_module.load()
    report = check(raw_input, cfg)
    print(render_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
