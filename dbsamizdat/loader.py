import inspect
from collections.abc import Iterable
from importlib import import_module
from importlib.util import find_spec
from logging import getLogger
from typing import Any, TypeGuard

from dbsamizdat.samizdat import (
    Samizdat,
    SamizdatFunction,
    SamizdatIndex,
    SamizdatMaterializedModel,
    SamizdatMaterializedQuerySet,
    SamizdatMaterializedView,
    SamizdatModel,
    SamizdatQuerySet,
    SamizdatTable,
    SamizdatTrigger,
    SamizdatView,
)

type SamizType = type[
    Samizdat
    | SamizdatFunction
    | SamizdatMaterializedModel
    | SamizdatMaterializedQuerySet
    | SamizdatMaterializedView
    | SamizdatModel
    | SamizdatQuerySet
    | SamizdatTable
    | SamizdatTrigger
    | SamizdatView
]

type SamizTypes = set[SamizType]

logger = getLogger(__name__)

AUTOLOAD_MODULENAME = "dbsamizdat_defs"


def filter_sds(inputklass: Any) -> TypeGuard[SamizType]:
    """
    Returns subclasses of subclasses of "samizdat"
    These are the classes which would be user-specified
    """
    subclasses_of = (
        SamizdatFunction,
        SamizdatIndex,
        SamizdatMaterializedModel,
        SamizdatMaterializedQuerySet,
        SamizdatMaterializedView,
        SamizdatModel,
        SamizdatQuerySet,
        SamizdatTable,
        SamizdatTrigger,
        SamizdatView,
    )
    return inspect.isclass(inputklass) and issubclass(inputklass, subclasses_of) and inputklass not in subclasses_of


def get_samizdats() -> Iterable[SamizType]:
    """
    Returns all subclasses of "Samizdat"
    where they are not considered abstract
    """

    def all_subclasses(cls=Samizdat):
        subs = cls.__subclasses__()
        yield from filter(filter_sds, subs)
        for c in subs:
            yield from all_subclasses(c)

    unique: dict[str, SamizType] = {}
    for elem in all_subclasses():
        unique.setdefault(elem.definition_hash(), elem)
    yield from unique.values()


def samizdats_in_module(mod) -> SamizTypes:
    """
    Returns the samizdat instances in a given module
    """
    return {thing for _, thing in inspect.getmembers(mod) if filter_sds(thing)}


def samizdats_in_app(app_name: str):
    """
    Returns the samizdat instances in a given app_name
    """
    module_name = f"{app_name}.{AUTOLOAD_MODULENAME}"
    try:
        has_defs = find_spec(module_name) is not None
    except ModuleNotFoundError:  # not an importable package, e.g. a path to an AppConfig
        return
    # An error inside the module is raised: skipping it would make sync drop every object it defines
    if has_defs:
        yield from samizdats_in_module(import_module(module_name))


def autodiscover_samizdats():
    """
    Search Django apps for "dbsamizdat_defs" files containing Samizdat models.
    Also includes modules specified in DBSAMIZDAT_MODULES setting.

    Yields:
        SamizType: Samizdat classes found in apps and DBSAMIZDAT_MODULES
    """
    try:
        from django.conf import settings

        if not settings.configured:
            logger.warning("Django settings not configured, skipping autodiscovery")
            return
    except ImportError:
        logger.warning("Django not available, skipping autodiscovery")
        return

    # First, discover from installed apps, by package name (an entry may be an AppConfig path)
    from django.apps import apps

    app_names = [config.name for config in apps.get_app_configs()] if apps.ready else settings.INSTALLED_APPS
    for app in app_names:
        yield from samizdats_in_app(app)

    # Then, include modules from DBSAMIZDAT_MODULES setting; these are named explicitly, so
    # failing to import one is an error
    for sdmod in getattr(settings, "DBSAMIZDAT_MODULES", []):
        yield from samizdats_in_module(import_module(sdmod))
