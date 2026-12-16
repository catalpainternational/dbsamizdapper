"""Print a per-module table of mutmut results from mutants/ (run `just mutate` first).

Score = killed / (killed + survived). Mutants no test reaches are counted apart, since they
say "nothing covers this" rather than "the tests miss this".
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from mutmut.stats import status_by_exit_code


def main(root: Path = Path("mutants")) -> int:
    metas = sorted(root.glob("dbsamizdat/**/*.py.meta"))
    if not metas:
        print("No results in mutants/; run `just mutate` first.", file=sys.stderr)
        return 1
    by_module: dict[str, Counter[str]] = defaultdict(Counter)
    for meta in metas:
        module = meta.relative_to(root).as_posix().removesuffix(".py.meta")
        for exit_code in json.loads(meta.read_text())["exit_code_by_key"].values():
            by_module[module][status_by_exit_code[exit_code]] += 1

    total: Counter[str] = Counter()
    print(f"{'module':<32} {'killed':>7} {'survived':>8} {'no tests':>8} {'score':>6}")
    for module, counts in sorted(by_module.items()):
        total.update(counts)
        print(_row(module, counts))
    print(_row("TOTAL", total))
    other = {k: v for k, v in total.items() if k not in {"killed", "survived", "no tests"}}
    if other:
        print(f"other: {other}")
    return 0


def _row(name: str, counts: Counter[str]) -> str:
    killed, survived = counts["killed"], counts["survived"]
    tested = killed + survived
    score = f"{100 * killed / tested:.0f}%" if tested else "-"
    return f"{name:<32} {killed:>7} {survived:>8} {counts['no tests']:>8} {score:>6}"


if __name__ == "__main__":
    sys.exit(main())
