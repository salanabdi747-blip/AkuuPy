"""Allow running the CLI with ``python -m akuupy``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
