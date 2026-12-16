"""Every `from dbsamizdat… import …` shown to users must work."""

import importlib
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
# The archived original README documents the old API on purpose.
SOURCES = [
    path
    for pattern in ("docs/**/*.md", "dbsamizdat/**/*.py", "examples/**/*.py", "README.md")
    for path in ROOT.glob(pattern)
    if path.name != "original-readme.md"
]
IMPORT_LINE = re.compile(r"from (dbsamizdat[\w.]*) import ([\w, ]+)")


def documented_imports():
    for path in SOURCES:
        for line in path.read_text().splitlines():
            if match := IMPORT_LINE.search(line):
                for name in match[2].split(","):
                    if name.strip():
                        yield pytest.param(
                            match[1], name.strip(), id=f"{path.relative_to(ROOT)}:{match[1]}.{name.strip()}"
                        )


@pytest.mark.unit
@pytest.mark.parametrize(("module", "name"), documented_imports())
def test_documented_import_works(module, name):
    assert hasattr(importlib.import_module(module), name), f"{module} has no {name}"
