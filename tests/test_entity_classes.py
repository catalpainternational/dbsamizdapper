"""Every entity type has one class that knows how to find and rebuild it, and the lists agree"""

from typing import get_args

import pytest

from dbsamizdat.loader import SamizType
from dbsamizdat.samizdat import BASE_CLASSES, ENTITY_CLASSES
from dbsamizdat.samtypes import entitypes


@pytest.mark.unit
def test_each_entity_type_has_exactly_one_entity_class():
    assert sorted(c.entity_type.name for c in ENTITY_CLASSES) == sorted(
        t.name for t in entitypes if t is not entitypes.UNDEFINED
    )


@pytest.mark.unit
@pytest.mark.parametrize("entity_class", ENTITY_CLASSES, ids=lambda c: c.__name__)
def test_each_entity_class_has_its_own_catalog_query(entity_class):
    assert f"'{entity_class.entity_type.name}'" in entity_class.catalog_query()


@pytest.mark.unit
def test_samiztype_names_every_base_class():
    (union,) = get_args(SamizType.__value__)
    assert set(BASE_CLASSES) <= set(get_args(union))
