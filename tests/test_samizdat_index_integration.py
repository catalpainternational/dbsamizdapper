"""SamizdatIndex and refresh_unique_columns against a real database"""

import pytest

from dbsamizdat import SamizdatIndex, SamizdatMaterializedView
from dbsamizdat.libdb import dbstate_equals_definedstate
from dbsamizdat.runner import cmd_nuke, cmd_refresh, cmd_sync, get_cursor


class IndexedCounts(SamizdatMaterializedView):
    refresh_concurrently = True
    refresh_unique_columns = ("n",)
    sql_template = "${preamble} SELECT generate_series(1, 3) AS n ${postamble}"


def index_names(cursor, table):
    cursor.execute("SELECT indexname FROM pg_indexes WHERE tablename = %s ORDER BY indexname", (table,))
    return [row[0] for row in cursor.fetchall()]


@pytest.mark.integration
def test_refresh_unique_columns_creates_the_index_a_concurrent_refresh_needs(clean_db):
    clean_db.samizdatmodules = []
    clean_db.belownodes = ()
    cmd_sync(clean_db, [IndexedCounts])

    with get_cursor(clean_db) as cursor:
        assert index_names(cursor, "IndexedCounts") == ["IndexedCounts_uidx"]
        cursor.execute(
            'SELECT indisunique FROM pg_index WHERE indexrelid = \'"public"."IndexedCounts_uidx"\'::regclass'
        )
        assert cursor.fetchone()[0] is True
        assert dbstate_equals_definedstate(cursor, [*IndexedCounts.sidekicks(), IndexedCounts]).issame

    # REFRESH ... CONCURRENTLY fails without a unique index
    cmd_refresh(clean_db)


@pytest.fixture
def plain_table(clean_db):
    with get_cursor(clean_db) as cursor:
        cursor.execute("DROP TABLE IF EXISTS index_target CASCADE")
        cursor.execute("CREATE TABLE index_target (id int PRIMARY KEY, name text)")
        cursor.execute("CREATE INDEX index_target_by_hand ON index_target (name)")
    yield clean_db
    with get_cursor(clean_db) as cursor:
        cursor.execute("DROP TABLE IF EXISTS index_target CASCADE")


def lower_name_index(template):
    return type(
        "IndexTargetLowerName",
        (SamizdatIndex,),
        {"on_table": "index_target", "deps_on_unmanaged": {"index_target"}, "sql_template": template},
    )


@pytest.mark.integration
def test_an_index_syncs_once_and_nuke_leaves_unmanaged_indexes_alone(plain_table):
    index = lower_name_index("${preamble} (lower(name))")
    cmd_sync(plain_table, [index])

    with get_cursor(plain_table) as cursor:
        assert index_names(cursor, "index_target") == [
            "IndexTargetLowerName",
            "index_target_by_hand",
            "index_target_pkey",
        ]
        assert dbstate_equals_definedstate(cursor, [index]).issame

    cmd_nuke(plain_table)

    with get_cursor(plain_table) as cursor:
        assert index_names(cursor, "index_target") == ["index_target_by_hand", "index_target_pkey"]


@pytest.mark.integration
def test_changing_an_index_definition_rebuilds_it(plain_table):
    cmd_sync(plain_table, [lower_name_index("${preamble} (lower(name))")])
    cmd_sync(plain_table, [lower_name_index("${preamble} (upper(name))")])

    with get_cursor(plain_table) as cursor:
        cursor.execute(
            "SELECT indexdef FROM pg_indexes WHERE indexname = 'IndexTargetLowerName'",
        )
        assert cursor.fetchone()[0] == (
            'CREATE INDEX "IndexTargetLowerName" ON public.index_target USING btree (upper(name))'
        )


@pytest.mark.integration
def test_the_unique_index_comes_back_when_its_view_is_rebuilt(clean_db):
    def counts_up_to(last):
        return type(
            "RebuiltCounts",
            (SamizdatMaterializedView,),
            {
                "refresh_concurrently": True,
                "refresh_unique_columns": ("n",),
                "sql_template": f"${{preamble}} SELECT generate_series(1, {last}) AS n ${{postamble}}",
            },
        )

    cmd_sync(clean_db, [counts_up_to(3)])
    cmd_sync(clean_db, [counts_up_to(5)])  # a new definition: the view is dropped with its index

    with get_cursor(clean_db) as cursor:
        assert index_names(cursor, "RebuiltCounts") == ["RebuiltCounts_uidx"]
        cursor.execute('SELECT count(*) FROM "RebuiltCounts"')
        assert cursor.fetchone()[0] == 5


@pytest.mark.integration
@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"unique": True}, 'CREATE UNIQUE INDEX "IndexTargetLowerName" ON public.index_target USING btree (name)'),
        ({"method": "hash"}, 'CREATE INDEX "IndexTargetLowerName" ON public.index_target USING hash (name)'),
    ],
)
def test_changing_unique_or_method_rebuilds_the_index(plain_table, change, expected):
    cmd_sync(plain_table, [lower_name_index("${preamble} (name)")])
    changed = type("IndexTargetLowerName", (lower_name_index("${preamble} (name)"),), change)
    cmd_sync(plain_table, [changed])

    with get_cursor(plain_table) as cursor:
        cursor.execute("SELECT indexdef FROM pg_indexes WHERE indexname = 'IndexTargetLowerName'")
        assert cursor.fetchone()[0] == expected


@pytest.mark.integration
def test_an_index_on_a_partitioned_table_is_recognised(clean_db):
    with get_cursor(clean_db) as cursor:
        cursor.execute("DROP TABLE IF EXISTS partitioned_target CASCADE")
        cursor.execute("CREATE TABLE partitioned_target (day date, n int) PARTITION BY RANGE (day)")
    index = type(
        "PartitionedTargetByDay",
        (SamizdatIndex,),
        {"on_table": "partitioned_target", "sql_template": "${preamble} (day)"},
    )
    try:
        cmd_sync(clean_db, [index])
        with get_cursor(clean_db) as cursor:
            assert dbstate_equals_definedstate(cursor, [index]).issame
    finally:
        with get_cursor(clean_db) as cursor:
            cursor.execute("DROP TABLE IF EXISTS partitioned_target CASCADE")
