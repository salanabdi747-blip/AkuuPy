#!/usr/bin/env python3
"""Project entry point for AkuuPy.

Examples
--------
    python main.py run examples/hello.ak
    python main.py translate examples/conditions.ak
    python main.py check examples/loops.ak
    python main.py keywords
"""

from akuupy.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
