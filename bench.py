"""Comprehensive benchmark suite for MarkupSafe escape operations.

Provides a registry-based framework for defining and running benchmark
scenarios across different escape implementations (native Python and
C speedups).

Usage::

    python bench.py
    python bench.py --category escape
    python bench.py --scenarios "short"
    python bench.py --implementations native
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from dataclasses import dataclass
from enum import Enum


class BenchmarkCategory(Enum):
    """Categories for organizing benchmark scenarios."""

    ESCAPE = "escape"
    MARKUP_OPS = "markup_ops"
    FORMAT = "format"


@dataclass(frozen=True)
class BenchmarkScenario:
    """Definition of a single benchmark scenario.

    :param name: Human-readable name for the scenario.
    :param setup_expr: Python expression that produces the test input value.
    :param bench_expr: Python expression to benchmark (executed repeatedly).
    :param category: Category for filtering and grouping results.
    """

    name: str
    setup_expr: str
    bench_expr: str
    category: BenchmarkCategory = BenchmarkCategory.ESCAPE


class BenchmarkRegistry:
    """Registry that collects and manages benchmark scenarios.

    Scenarios are registered and can be filtered by category or name
    pattern before execution.
    """

    def __init__(self) -> None:
        self._scenarios: list[BenchmarkScenario] = []

    def register(self, scenario: BenchmarkScenario) -> None:
        """Add a scenario to the registry."""
        self._scenarios.append(scenario)

    def get_scenarios(
        self,
        category: BenchmarkCategory | None = None,
        pattern: str | None = None,
    ) -> list[BenchmarkScenario]:
        """Return scenarios filtered by category and/or name pattern."""
        result = self._scenarios
        if category is not None:
            result = [s for s in result if s.category == category]
        if pattern is not None:
            result = [s for s in result if pattern.lower() in s.name.lower()]
        return list(result)

    def __len__(self) -> int:
        return len(self._scenarios)


# ---------------------------------------------------------------------------
# Global benchmark registry
# ---------------------------------------------------------------------------
registry = BenchmarkRegistry()

# Escape performance scenarios
for _name, _expr in (
    ("short escape", '"<strong>Hello, World!</strong>"'),
    ("long escape", '"Hello, World!" * 1000'),
    ("short plain", '"Hello, World!"'),
    ("long plain", '"Hello, World!" * 1000'),
    ("long suffix", '"<strong>Hello, World!</strong>" + "x" * 100_000'),
):
    registry.register(
        BenchmarkScenario(name=_name, setup_expr=_expr, bench_expr="escape(s)")
    )

# Markup string operation scenarios
registry.register(
    BenchmarkScenario(
        name="markup join",
        setup_expr='["<em>a</em>", "b & c", "<strong>d</strong>"]',
        bench_expr='Markup(", ").join(s)',
        category=BenchmarkCategory.MARKUP_OPS,
    )
)
registry.register(
    BenchmarkScenario(
        name="markup concat",
        setup_expr='"<script>alert(1)</script>"',
        bench_expr='Markup("<em>") + s',
        category=BenchmarkCategory.MARKUP_OPS,
    )
)

# Format operation scenarios
registry.register(
    BenchmarkScenario(
        name="markup format",
        setup_expr='"<User 1>"',
        bench_expr='Markup("<em>{0}</em>").format(s)',
        category=BenchmarkCategory.FORMAT,
    )
)
registry.register(
    BenchmarkScenario(
        name="markup mod",
        setup_expr='"<User 1>"',
        bench_expr='Markup("<em>%s</em>") % s',
        category=BenchmarkCategory.FORMAT,
    )
)

# Entity replacement scenarios (per-character benchmarks)
for _char_name, _char_expr in (
    ("ampersand", '"&" * 500'),
    ("angle brackets", '"<>" * 500'),
    ("single quotes", "\"'\" * 500"),
    ("double quotes", "'\"' * 500"),
    ("mixed entities", '"<strong>&amp;</strong>" * 100'),
):
    registry.register(
        BenchmarkScenario(
            name=f"entity {_char_name}",
            setup_expr=_char_expr,
            bench_expr="escape(s)",
        )
    )


# ---------------------------------------------------------------------------
# Benchmark execution helpers
# ---------------------------------------------------------------------------


def build_setup_code(scenario: BenchmarkScenario, mod: str) -> str:
    """Build the complete setup code for a pyperf benchmark run.

    Constructs a setup string that imports the specified implementation
    module, patches it into markupsafe, and initialises the test data.
    """
    return (
        "import markupsafe\n"
        f"from markupsafe._{mod} import _escape_inner\n"
        "markupsafe._escape_inner = _escape_inner\n"
        "from markupsafe import escape, Markup\n"
        f"s = {scenario.setup_expr}"
    )


def run_benchmark(scenario: BenchmarkScenario, mod: str) -> None:
    """Run a single benchmark scenario with the given implementation."""
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pyperf",
            "timeit",
            "--name",
            f"{scenario.name} {mod}",
            "-s",
            build_setup_code(scenario, mod),
            scenario.bench_expr,
        ]
    )


def run_suite(
    scenarios: list[BenchmarkScenario] | None = None,
    implementations: list[str] | None = None,
) -> None:
    """Run a complete benchmark suite.

    :param scenarios: Scenarios to run.  Defaults to all registered.
    :param implementations: Implementation names to test.  Defaults to
        ``["native", "speedups"]``.
    """
    if scenarios is None:
        scenarios = registry.get_scenarios()
    if implementations is None:
        implementations = ["native", "speedups"]

    for scenario in scenarios:
        for mod in implementations:
            run_benchmark(scenario, mod)


# ---------------------------------------------------------------------------
# CLI entry-point
# ---------------------------------------------------------------------------


def main() -> None:
    """CLI entry point for the benchmark suite."""
    parser = argparse.ArgumentParser(
        description="MarkupSafe Benchmark Suite",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--scenarios",
        type=str,
        default=None,
        help="Filter scenarios by name pattern",
    )
    parser.add_argument(
        "--category",
        type=str,
        default=None,
        choices=[c.value for c in BenchmarkCategory],
        help="Filter by benchmark category",
    )
    parser.add_argument(
        "--implementations",
        type=str,
        nargs="+",
        default=["native", "speedups"],
        help="Implementations to benchmark (default: native speedups)",
    )
    args = parser.parse_args()

    category = BenchmarkCategory(args.category) if args.category else None
    scenarios = registry.get_scenarios(category=category, pattern=args.scenarios)

    if not scenarios:
        print("No matching scenarios found.", file=sys.stderr)
        sys.exit(1)

    print(f"Running {len(scenarios)} scenarios across {args.implementations}...")
    run_suite(scenarios=scenarios, implementations=args.implementations)


if __name__ == "__main__":
    main()
