import warnings
from collections.abc import Iterable
from json import loads as jsonloads
from typing import NamedTuple

from dbsamizdat.loader import SamizType, filter_sds
from dbsamizdat.samizdat import ENTITY_CLASSES, Samizdat

from .samtypes import Cursor, StateTuple, entitypes

COMMENT_MAGIC = """{"dbsamizdat": {"version":"""


def get_dbstate(
    cursor: "Cursor",
) -> Iterable[StateTuple]:
    """
    Every object in the database that carries a dbsamizdat signature, one StateTuple each,
    with the definition hash taken from the signature. Each entity class supplies its own
    catalog query.
    """
    for entity_class in ENTITY_CLASSES:
        cursor.execute(entity_class.catalog_query())
        items = (StateTuple(*c) for c in cursor.fetchall())
        for item in items:
            if not (item.commentcontent and item.commentcontent.startswith(COMMENT_MAGIC)):
                continue
            try:
                meta = jsonloads(item.commentcontent)["dbsamizdat"]
                hashattr = "sql_template_hash" if meta["version"] == 0 else "definition_hash"
                yield item._replace(definition_hash=meta[hashattr])
            except Exception as E:
                warnings.warn(f"{E}", stacklevel=2)
                continue


_ENTITY_CLASS_FOR = {c.entity_type: c for c in ENTITY_CLASSES}


def dbinfo_to_class(info: StateTuple) -> type[Samizdat]:
    """
    Reconstruct a class out of information found in the DB
    """
    return _ENTITY_CLASS_FOR[entitypes[info.objecttype]].from_catalog_row(info)


class DBComparison(NamedTuple):
    issame: bool
    excess_dbstate: Iterable[SamizType]
    excess_definedstate: Iterable[SamizType]


def dbstate_equals_definedstate(cursor: Cursor, samizdats: Iterable[SamizType]):
    """
    Returns whether there are id's to add or remove and if so which
    samizdat classes (by id) need to be added or removed to sync database
    """

    current_state = get_dbstate(cursor)
    state_to_classes = (dbinfo_to_class(s) for s in current_state)

    dbstate = {ds.head_id(): ds for ds in state_to_classes if filter_sds(ds)}
    definedstate = {ds.head_id(): ds for ds in samizdats}

    db_keys = dbstate.keys()
    defined_keys = definedstate.keys()

    return DBComparison(
        issame=db_keys == defined_keys,
        excess_dbstate={dbstate[k] for k in db_keys - defined_keys},
        excess_definedstate={definedstate[k] for k in defined_keys - db_keys},
    )
