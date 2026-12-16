"""
Helper functions for runner module.

This module contains utility functions used by the command runner:
- vprint: Conditional printing/logging
- timer: Timing generator for performance monitoring
- choose_samizdats, get_sds: which samizdats a run covers
- import_samizdat_modules: Import modules containing samizdat classes
"""

import sys
from collections.abc import Generator
from importlib import import_module
from logging import getLogger
from time import monotonic

from ..libgraph import depsort_with_sidekicks, sanity_check
from ..loader import SamizType, autodiscover_samizdats, get_samizdats, samizdats_in_module
from .types import ArgType

logger = getLogger(__name__)


def vprint(args: ArgType, *pargs, **pkwargs):
    """
    Conditional print/log based on args settings.

    Args:
        args: ArgType with verbosity and log_rather_than_print settings
        *pargs: Arguments to print/log
        **pkwargs: Keyword arguments passed to print

    Behavior:
        - If log_rather_than_print: logs to logger
        - If verbosity > 0: prints to stderr
        - Otherwise: silent
    """
    if args.log_rather_than_print:
        logger.info(" ".join(map(str, pargs)))
    elif args.verbosity:
        # sys.stderr is looked up on each call, so redirecting it (as pytest does) works
        print(*pargs, file=sys.stderr, flush=True, **pkwargs)


def timer() -> Generator[float]:
    """
    Generator to show time elapsed since the last iteration.

    Yields:
        float: Elapsed time in seconds since last yield

    Example:
        >>> t = timer()
        >>> next(t)  # Initialize
        0.0
        >>> # ... do work ...
        >>> next(t)  # Get elapsed time
        0.523
    """
    last = monotonic()
    while True:
        cur = monotonic()
        yield (cur - last)
        last = cur


def import_samizdat_modules(module_names: list[str]):
    """
    Import modules containing samizdat class definitions.

    Args:
        module_names: List of module names (e.g., ["myapp.views", "myapp.models"])

    Returns:
        list: List of imported module objects

    Raises:
        ImportError: If any module cannot be imported

    Example:
        >>> modules = import_samizdat_modules(["myapp.dbsamizdat_defs"])
        >>> samizdats = [sd for m in modules for sd in samizdats_in_module(m)]
    """
    modules = []
    for module_name in module_names:
        module = import_module(module_name) if module_name not in sys.modules else sys.modules[module_name]
        modules.append(module)
    return modules


def choose_samizdats(
    in_django: bool = False,
    samizdats: list[SamizType] | None = None,
    samizdatmodules: list[str] | tuple[str, ...] | None = None,
) -> set[SamizType]:
    """
    The samizdats a run covers, before they are checked and sorted.

    The first source given wins:

    1. the classes passed in `samizdats` (an empty list means none);
    2. the modules named in `samizdatmodules`;
    3. in Django, the installed apps' `dbsamizdat_defs` and the `DBSAMIZDAT_MODULES` setting;
    4. outside Django, every samizdat class the program has imported.

    An empty `samizdatmodules` (`[]` or `()`) means no modules were named, the same as `None`.
    """
    if samizdats is not None:
        return set(samizdats)
    if samizdatmodules:
        modules = import_samizdat_modules(list(samizdatmodules))
        return {sd for module in modules for sd in samizdats_in_module(module)}
    if in_django:
        return set(autodiscover_samizdats())
    return set(get_samizdats())


def checked_and_sorted(samizdats: set[SamizType]):
    """
    Check the samizdats, add their sidekicks and sort them in dependency order.

    Raises:
        NameClashError, DanglingReferenceError, DependencyCycleError, TypeConfusionError
    """
    sanity_check(samizdats)
    sorted_sds = list(depsort_with_sidekicks(samizdats))
    sanity_check(sorted_sds)  # again: the sidekicks are new
    return sorted_sds


def get_sds(
    in_django: bool = False,
    samizdats: list[SamizType] | None = None,
    samizdatmodules: list[str] | tuple[str, ...] | None = None,
):
    """
    The samizdats a run covers, checked and sorted in dependency order, sidekicks included.

    Which samizdats are chosen is described in `choose_samizdats`.

    Raises:
        NameClashError: If duplicate names detected
        DanglingReferenceError: If missing dependencies
        DependencyCycleError: If circular dependencies
        TypeConfusionError: If managed/unmanaged confusion
        ImportError: If samizdatmodules contains invalid module names

    Example:
        >>> samizdats = get_sds(samizdats=[MyView, MyTable])
        >>> samizdats = get_sds(samizdatmodules=["myapp.views", "myapp.models"])
        >>> samizdats = get_sds()  # every samizdat class imported so far
    """
    return checked_and_sorted(choose_samizdats(in_django, samizdats, samizdatmodules))
