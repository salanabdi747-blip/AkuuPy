#!/usr/bin/env python3
"""Run the stdlib-only AkuuPy benchmark suite.

The workloads use only language features available in AkuuPy 0.5.0 and
0.6.0, so the same script can benchmark a published baseline archive and the
current checkout:

    python tools/benchmarks.py --root <extracted-0.5.0>
    python tools/benchmarks.py --root .

Each workload runs ``--repeats`` times in fresh interpreters.  Reported times
exclude the one warm-up execution used to validate the expected output.
"""

from __future__ import annotations

import argparse
import io
import json
import platform
import statistics
import sys
import time
from pathlib import Path

WORKLOADS: dict[str, tuple[str, str]] = {
    "numeric_loop": (
        "total = 0\n"
        "i = 0\n"
        "inta i < 3000:\n"
        "    total += (i * 3) % 7\n"
        "    i += 1\n"
        "daabac(total)\n",
        "8999\n",
    ),
    "function_calls": (
        "shaqo fib(n):\n"
        "    haddii n < 2:\n"
        "        soo_celi n\n"
        "    soo_celi fib(n - 1) + fib(n - 2)\n"
        "daabac(fib(13))\n",
        "233\n",
    ),
    "list_build_sort": (
        "values = []\n"
        "i = 0\n"
        "inta i < 1500:\n"
        "    values.append((i * 37) % 1009)\n"
        "    i += 1\n"
        "values.sort()\n"
        "daabac(len(values), values[0], values[-1])\n",
        "1500 0 1008\n",
    ),
    "dict_loop": (
        "d = {}\n"
        "i = 0\n"
        "inta i < 1500:\n"
        "    d[str(i % 200)] = i\n"
        "    i += 1\n"
        "total = 0\n"
        "i = 0\n"
        "inta i < 1500:\n"
        "    total += d.get(str(i % 200), 0)\n"
        "    i += 1\n"
        "daabac(len(d), total)\n",
        "200 2104250\n",
    ),
    "string_ops": (
        "parts = []\n"
        "i = 0\n"
        "inta i < 800:\n"
        "    parts.append('item-' + str(i))\n"
        "    i += 1\n"
        "text = ','.join(parts)\n"
        "daabac(len(text), text.count('item'))\n",
        "7089 800\n",
    ),
    "exceptions": (
        "count = 0\n"
        "i = 0\n"
        "inta i < 1500:\n"
        "    isku_day:\n"
        "        haddii i % 3 == 0:\n"
        "            tuur_qalad ValueError('x')\n"
        "        count += 1\n"
        "    haddii_qalad_dhaco ValueError:\n"
        "        count += 2\n"
        "    i += 1\n"
        "daabac(count)\n",
        "2000\n",
    ),
    "math_loop": (
        "soo_geli stdlib.xisaab as x\n"
        "total = 0.0\n"
        "i = 1\n"
        "inta i < 1001:\n"
        "    total += x.sqrt(i) + x.sin(i * 0.01)\n"
        "    i += 1\n"
        "daabac(round(total, 6))\n",
        "21281.089497\n",
    ),
    "class_methods": (
        "fasal Point:\n"
        "    shaqo __init__(self, x, y):\n"
        "        self.x = x\n"
        "        self.y = y\n"
        "    shaqo norm2(self):\n"
        "        soo_celi self.x * self.x + self.y * self.y\n"
        "total = 0\n"
        "i = 0\n"
        "inta i < 1000:\n"
        "    p = Point(i, i + 1)\n"
        "    total += p.norm2()\n"
        "    i += 1\n"
        "daabac(total)\n",
        "666667000\n",
    ),
}


def _load_interpreter(root: Path):
    root_text = str(root.resolve())
    if root_text in sys.path:
        sys.path.remove(root_text)
    sys.path.insert(0, root_text)
    import akuupy

    module_path = Path(akuupy.__file__).resolve()
    if not module_path.is_relative_to(root.resolve()):
        raise RuntimeError(
            f"loaded akuupy from {module_path}, expected under {root.resolve()}"
        )
    return akuupy


def run_benchmarks(root: Path, repeats: int) -> dict[str, object]:
    akuupy = _load_interpreter(root)
    results: dict[str, dict[str, object]] = {}
    for name, (source, expected) in WORKLOADS.items():
        stdout = io.StringIO()
        interpreter = akuupy.Interpreter(stdout=stdout)
        interpreter.run(source, filename=f"<benchmark:{name}>")
        actual = stdout.getvalue()
        if actual != expected:
            raise RuntimeError(
                f"benchmark {name!r} output mismatch: {actual!r} != {expected!r}"
            )
        samples: list[float] = []
        for _ in range(repeats):
            stdout = io.StringIO()
            interpreter = akuupy.Interpreter(stdout=stdout)
            started = time.perf_counter()
            interpreter.run(source, filename=f"<benchmark:{name}>")
            elapsed = time.perf_counter() - started
            if stdout.getvalue() != expected:
                raise RuntimeError(f"benchmark {name!r} became nondeterministic")
            samples.append(elapsed * 1000.0)
        results[name] = {
            "median_ms": round(statistics.median(samples), 3),
            "min_ms": round(min(samples), 3),
            "max_ms": round(max(samples), 3),
            "samples_ms": [round(sample, 3) for sample in samples],
        }
    total_median = round(
        sum(float(item["median_ms"]) for item in results.values()), 3
    )
    import akuupy

    return {
        "akuupy_version": akuupy.__version__,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "root": str(root.resolve()),
        "repeats": repeats,
        "workloads": results,
        "total_median_ms": total_median,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Project or extracted-archive root to benchmark.",
    )
    parser.add_argument(
        "--repeats",
        type=int,
        default=5,
        help="Measured repetitions per workload (default: 5).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON instead of a text table.",
    )
    args = parser.parse_args(argv)
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")
    report = run_benchmarks(args.root, args.repeats)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    print(
        f"AkuuPy {report['akuupy_version']} benchmarks | "
        f"Python {report['python']} | {report['platform']}"
    )
    print(f"root: {report['root']} | repeats: {report['repeats']}")
    print(f"{'workload':<20} {'median ms':>10} {'min ms':>10} {'max ms':>10}")
    workloads = report["workloads"]
    assert isinstance(workloads, dict)
    for name, item in workloads.items():
        assert isinstance(item, dict)
        print(
            f"{name:<20} {item['median_ms']:>10.3f} "
            f"{item['min_ms']:>10.3f} {item['max_ms']:>10.3f}"
        )
    print(f"{'total (medians)':<20} {report['total_median_ms']:>10.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
