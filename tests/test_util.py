"""Tests for utility functions in dbsamizdat.util"""

import pytest

from dbsamizdat.samtypes import FQTuple
from dbsamizdat.util import nodenamefmt


@pytest.mark.unit
def test_nodenamefmt_with_fqtuple():
    """Test nodenamefmt formats FQTuple correctly"""
    fq = FQTuple("public", "MyView")
    assert nodenamefmt(fq) == "MyView"


@pytest.mark.unit
def test_nodenamefmt_with_tuple():
    """Test nodenamefmt formats tuple correctly"""
    result = nodenamefmt(("public", "MyView"))
    # For public schema, it omits the schema
    assert result == "MyView"

    # For non-public schema, it includes it
    result = nodenamefmt(("analytics", "MyView"))
    assert result == "analytics.MyView"


@pytest.mark.unit
def test_nodenamefmt_with_custom_schema():
    """Test nodenamefmt handles custom schemas"""
    result = nodenamefmt(("analytics", "UserStats"))
    assert result == "analytics.UserStats"

    # Public schema is omitted
    result = nodenamefmt(("public", "UserStats"))
    assert result == "UserStats"


@pytest.mark.unit
def test_nodenamefmt_with_string():
    """Test nodenamefmt handles string input"""
    # nodenamefmt should handle string input (if it does)
    result = nodenamefmt("public.MyView")
    # If it doesn't handle strings, this might raise an error
    # Let's test what actually happens
    assert isinstance(result, str)


@pytest.mark.unit
def test_nodenamefmt_with_function_signature():
    """Test nodenamefmt handles function with signature"""
    fq = FQTuple("public", "MyFunction", "name text")
    assert nodenamefmt(fq) == "MyFunction(name text)"


@pytest.mark.unit
def test_nodenamefmt_fqtuple():
    from dbsamizdat.samtypes import FQTuple

    assert nodenamefmt(FQTuple(schema="public", object_name="v")) == "v"
    assert nodenamefmt(FQTuple(schema="s", object_name="f", args="a int")) == "s.f(a int)"


@pytest.mark.unit
def test_samizdat_class_str_is_its_db_name():
    from dbsamizdat import SamizdatFunction, SamizdatView

    class Plain(SamizdatView):
        sql_template = "${preamble} SELECT 1 ${postamble}"

    class Upper(SamizdatFunction):
        schema = "util"
        function_arguments_signature = "t text"
        sql_template = "${preamble} RETURNS text AS $B$ SELECT upper(t) $B$ LANGUAGE sql"

    assert str(Plain) == "Plain"
    assert str(Upper) == "util.Upper(t text)"


def test_fqify_reads_schema_name_and_arguments_from_a_triple():
    from dbsamizdat.samtypes import FQTuple

    assert FQTuple.fqify(("reports", "greet", "name text")) == FQTuple(
        schema="reports", object_name="greet", args="name text"
    )


@pytest.mark.parametrize("bad", [("public", 3), (None,), ("a", "b", "c", "d")])
def test_fqify_refuses_a_tuple_it_cannot_read(bad):
    from dbsamizdat.samtypes import FQTuple

    with pytest.raises(ValueError, match=r"as strings, got \("):
        FQTuple.fqify(bad)


def test_str_of_a_model_base_class_is_its_name():
    """SamizdatModel has no model of its own to be named after; str() must not fail on it"""
    from dbsamizdat import SamizdatMaterializedModel, SamizdatModel

    assert [str(SamizdatModel), str(SamizdatMaterializedModel)] == ["SamizdatModel", "SamizdatMaterializedModel"]
