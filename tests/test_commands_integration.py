"""
Integration tests for command functions (cmd_sync, cmd_refresh, cmd_nuke, cmd_diff).

These tests require a database connection and test the full command execution flow.
"""

import pytest

from dbsamizdat.runner import cmd_diff, cmd_nuke, cmd_refresh, cmd_sync, get_cursor
from dbsamizdat.samizdat import SamizdatMaterializedView, SamizdatView

# ==================== Test Samizdat Definitions ====================


class BaseView(SamizdatView):
    """Base view for dependency testing"""

    sql_template = """
        ${preamble}
        SELECT 1 as value
        ${postamble}
    """


class DependentView(SamizdatView):
    """View that depends on BaseView"""

    deps_on = {BaseView}
    sql_template = """
        ${preamble}
        SELECT * FROM "BaseView"
        ${postamble}
    """


class MaterializedView(SamizdatMaterializedView):
    """Materialized view for refresh testing"""

    deps_on = {BaseView}
    sql_template = """
        ${preamble}
        SELECT * FROM "BaseView"
        ${postamble}
    """


class AnotherMaterializedView(SamizdatMaterializedView):
    """Another materialized view for refresh filtering"""

    deps_on = {DependentView}
    sql_template = """
        ${preamble}
        SELECT * FROM "DependentView"
        ${postamble}
    """


# ==================== cmd_sync Tests ====================


@pytest.mark.integration
def test_cmd_sync_creates_views(clean_db):
    """Test that cmd_sync creates views in the database"""
    args = clean_db
    args.samizdatmodules = []

    cmd_sync(args, [BaseView, DependentView])

    with get_cursor(args) as cursor:
        cursor.execute("""
            SELECT viewname FROM pg_views
            WHERE schemaname = 'public'
            AND viewname IN ('BaseView', 'DependentView')
        """)
        views = {row[0] for row in cursor.fetchall()}
        assert views == {"BaseView", "DependentView"}


@pytest.mark.integration
def test_cmd_sync_drops_excess_views(clean_db):
    """Test that cmd_sync drops views that are no longer defined"""
    args = clean_db
    args.samizdatmodules = []

    # First sync creates views
    cmd_sync(args, [BaseView, DependentView])

    # Second sync with fewer views should drop the extra one
    cmd_sync(args, [BaseView])

    with get_cursor(args) as cursor:
        cursor.execute("""
            SELECT viewname FROM pg_views
            WHERE schemaname = 'public'
            AND viewname = 'DependentView'
        """)
        assert cursor.fetchone() is None


@pytest.mark.integration
def test_cmd_sync_idempotent(clean_db):
    """Test that running cmd_sync twice produces no changes"""
    args = clean_db
    args.samizdatmodules = []

    # First sync
    cmd_sync(args, [BaseView, DependentView])

    # Second sync should detect no differences
    # This tests the early return in cmd_sync when db_compare.issame is True
    cmd_sync(args, [BaseView, DependentView])

    # Verify views still exist
    with get_cursor(args) as cursor:
        cursor.execute("""
            SELECT COUNT(*) FROM pg_views
            WHERE schemaname = 'public'
            AND viewname IN ('BaseView', 'DependentView')
        """)
        assert cursor.fetchone()[0] == 2


@pytest.mark.integration
def test_cmd_sync_with_materialized_views(clean_db):
    """Test that cmd_sync creates and refreshes materialized views"""
    args = clean_db
    args.samizdatmodules = []

    cmd_sync(args, [BaseView, MaterializedView])

    with get_cursor(args) as cursor:
        # Check materialized view exists
        cursor.execute("""
            SELECT matviewname FROM pg_matviews
            WHERE schemaname = 'public'
            AND matviewname = 'MaterializedView'
        """)
        assert cursor.fetchone() is not None

        # Verify it has data
        cursor.execute('SELECT COUNT(*) FROM "MaterializedView"')
        assert cursor.fetchone()[0] > 0


@pytest.mark.integration
def test_cmd_sync_handles_dependency_order(clean_db):
    """Test that cmd_sync handles dependencies correctly"""
    args = clean_db
    args.samizdatmodules = []

    # DependentView depends on BaseView, so BaseView must be created first
    cmd_sync(args, [DependentView, BaseView])

    with get_cursor(args) as cursor:
        cursor.execute("""
            SELECT viewname FROM pg_views
            WHERE schemaname = 'public'
            AND viewname IN ('BaseView', 'DependentView')
            ORDER BY viewname
        """)
        views = [row[0] for row in cursor.fetchall()]
        assert views == ["BaseView", "DependentView"]


# ==================== cmd_refresh Tests ====================


@pytest.mark.integration
def test_cmd_refresh_refreshes_all_materialized_views(clean_db):
    """Test that cmd_refresh refreshes all materialized views"""
    args = clean_db
    args.samizdatmodules = []
    args.belownodes = ()  # Ensure belownodes is empty to refresh all

    # Create views and materialized views (include all dependencies)
    cmd_sync(args, [BaseView, DependentView, MaterializedView, AnotherMaterializedView])

    # Refresh all materialized views
    cmd_refresh(args)

    with get_cursor(args) as cursor:
        # Verify both materialized views exist and have data
        cursor.execute("""
            SELECT matviewname FROM pg_matviews
            WHERE schemaname = 'public'
            AND matviewname IN ('MaterializedView', 'AnotherMaterializedView')
        """)
        matviews = {row[0] for row in cursor.fetchall()}
        assert matviews == {"MaterializedView", "AnotherMaterializedView"}

        # Verify they have data (were refreshed)
        cursor.execute('SELECT COUNT(*) FROM "MaterializedView"')
        assert cursor.fetchone()[0] > 0


@pytest.mark.integration
def test_cmd_refresh_with_belownodes_filter(clean_db):
    """Test that cmd_refresh only refreshes views below specified nodes"""
    args = clean_db
    args.samizdatmodules = []

    # Create views with dependencies:
    # BaseView -> DependentView -> AnotherMaterializedView
    # BaseView -> MaterializedView
    cmd_sync(args, [BaseView, DependentView, MaterializedView, AnotherMaterializedView])

    # Refresh only views below DependentView
    args.belownodes = [DependentView]
    cmd_refresh(args)

    # Both materialized views should still exist
    # (This tests the filtering logic, actual refresh happens)
    with get_cursor(args) as cursor:
        cursor.execute("""
            SELECT matviewname FROM pg_matviews
            WHERE schemaname = 'public'
        """)
        matviews = {row[0] for row in cursor.fetchall()}
        assert "AnotherMaterializedView" in matviews


@pytest.mark.integration
def test_cmd_refresh_with_invalid_belownodes(clean_db):
    """Test that cmd_refresh raises error for unknown belownodes"""
    args = clean_db
    args.samizdatmodules = []
    args.belownodes = [("public", "NonExistentView")]

    with pytest.raises(ValueError, match="Unknown rootnodes"):
        cmd_refresh(args)


@pytest.mark.integration
def test_cmd_refresh_empty_when_no_materialized_views(clean_db):
    """Test that cmd_refresh handles case with no materialized views in DB"""
    args = clean_db
    args.samizdatmodules = []
    args.belownodes = ()  # Ensure belownodes is empty

    # Create only regular views (no materialized views)
    cmd_sync(args, [BaseView, DependentView])

    # cmd_refresh will discover MaterializedView from code but it doesn't exist in DB
    # cmd_refresh now filters to only matviews that exist in DB, so it will do nothing
    cmd_refresh(args)  # Should complete without error

    # Verify no materialized views exist in DB
    with get_cursor(args) as cursor:
        cursor.execute("""
            SELECT COUNT(*) FROM pg_matviews
            WHERE schemaname = 'public'
        """)
        assert cursor.fetchone()[0] == 0


# ==================== cmd_nuke Tests ====================


@pytest.mark.integration
def test_cmd_nuke_drops_all_views(clean_db):
    """Test that cmd_nuke drops all dbsamizdat-managed views"""
    args = clean_db
    args.samizdatmodules = []

    # Create views
    cmd_sync(args, [BaseView, DependentView, MaterializedView])

    # Nuke everything
    cmd_nuke(args)

    with get_cursor(args) as cursor:
        # Check no views remain
        cursor.execute("""
            SELECT COUNT(*) FROM pg_views
            WHERE schemaname = 'public'
            AND viewname IN ('BaseView', 'DependentView')
        """)
        assert cursor.fetchone()[0] == 0

        # Check no materialized views remain
        cursor.execute("""
            SELECT COUNT(*) FROM pg_matviews
            WHERE schemaname = 'public'
            AND matviewname = 'MaterializedView'
        """)
        assert cursor.fetchone()[0] == 0


@pytest.mark.integration
def test_cmd_nuke_idempotent(clean_db):
    """Test that running cmd_nuke twice doesn't error"""
    args = clean_db
    args.samizdatmodules = []

    # Create and nuke
    cmd_sync(args, [BaseView])
    cmd_nuke(args)

    # Nuke again should not error
    cmd_nuke(args)


@pytest.mark.integration
def test_cmd_nuke_with_specific_samizdats(clean_db):
    """Test that cmd_nuke can target specific samizdats"""
    args = clean_db
    args.samizdatmodules = []

    # Create multiple views
    cmd_sync(args, [BaseView, DependentView])

    # Nuke only one
    cmd_nuke(args, samizdats=[BaseView])

    with get_cursor(args) as cursor:
        # BaseView should be gone
        cursor.execute("""
            SELECT viewname FROM pg_views
            WHERE schemaname = 'public'
            AND viewname = 'BaseView'
        """)
        assert cursor.fetchone() is None

        # DependentView goes too: dropping BaseView cascades to what depends on it
        cursor.execute("""
            SELECT viewname FROM pg_views
            WHERE schemaname = 'public'
            AND viewname = 'DependentView'
        """)
        assert cursor.fetchone() is None


@pytest.mark.integration
def test_cmd_nuke_with_specific_samizdats_leaves_the_others(clean_db):
    """Nuking a list drops only that list (and what cascades from it), not every samizdat"""
    args = clean_db

    class Kept(SamizdatView):
        sql_template = "${preamble} SELECT 1 AS one ${postamble}"

    cmd_sync(args, [BaseView, Kept])

    cmd_nuke(args, samizdats=[BaseView])

    with get_cursor(args) as cursor:
        cursor.execute(
            "SELECT viewname FROM pg_views WHERE schemaname = 'public' AND viewname IN ('BaseView', 'Kept')"
        )
        assert [row[0] for row in cursor.fetchall()] == ["Kept"]


# ==================== cmd_diff Tests ====================


@pytest.mark.integration
def test_cmd_diff_with_modules_says_whether_the_database_matches(clean_db):
    """diff exits 0 when the named modules' samizdats are all in the database, 102 when one is missing"""
    args = clean_db
    args.samizdatmodules = ["tests.test_modules.module_with_matview"]
    cmd_sync(args)

    with pytest.raises(SystemExit) as exited:
        cmd_diff(args)
    assert exited.value.code == 0

    with get_cursor(args) as cursor:
        cursor.execute('DROP MATERIALIZED VIEW "MatViewInModule"')

    with pytest.raises(SystemExit) as exited:
        cmd_diff(args)
    assert exited.value.code == 102


# ==================== Transaction Discipline Tests ====================


@pytest.mark.integration
def test_cmd_sync_with_checkpoint_transaction(clean_db):
    """Test that cmd_sync works with checkpoint transaction discipline"""
    args = clean_db
    args.txdiscipline = "checkpoint"
    args.samizdatmodules = []

    cmd_sync(args, [BaseView, DependentView])

    with get_cursor(args) as cursor:
        cursor.execute("""
            SELECT COUNT(*) FROM pg_views
            WHERE schemaname = 'public'
            AND viewname IN ('BaseView', 'DependentView')
        """)
        assert cursor.fetchone()[0] == 2


@pytest.mark.integration
def test_cmd_sync_with_jumbo_transaction(clean_db):
    """Test that cmd_sync works with jumbo transaction discipline"""
    args = clean_db
    args.txdiscipline = "jumbo"
    args.samizdatmodules = []

    cmd_sync(args, [BaseView, DependentView])

    with get_cursor(args) as cursor:
        cursor.execute("""
            SELECT COUNT(*) FROM pg_views
            WHERE schemaname = 'public'
            AND viewname IN ('BaseView', 'DependentView')
        """)
        assert cursor.fetchone()[0] == 2


@pytest.mark.integration
def test_cmd_sync_with_dryrun_transaction(clean_db):
    """Test that cmd_sync with dryrun doesn't modify database"""
    args = clean_db
    args.txdiscipline = "dryrun"
    args.samizdatmodules = []

    # Dryrun should not create views
    cmd_sync(args, [BaseView, DependentView])

    with get_cursor(args) as cursor:
        cursor.execute("""
            SELECT COUNT(*) FROM pg_views
            WHERE schemaname = 'public'
            AND viewname IN ('BaseView', 'DependentView')
        """)
        # Dryrun should not create anything
        assert cursor.fetchone()[0] == 0


@pytest.mark.integration
@pytest.mark.parametrize(
    ("synced", "compared", "exit_code"),
    [
        (["sample_app.dbsamizdat_defs"], ["sample_app.dbsamizdat_defs"], 0),
        (["sample_app.dbsamizdat_defs"], ["tests.test_modules"], 101),  # only the DB has objects
        ([], ["sample_app.dbsamizdat_defs"], 102),  # only the code has objects
        (["sample_app.dbsamizdat_defs"], ["sample_app.test_samizdats"], 103),  # both have extras
    ],
)
def test_cmd_diff_exit_code_says_which_side_differs(clean_db, synced, compared, exit_code):
    """`dbsamizdat diff` exits 101, 102 or 103 as its --help promises, and 0 when in step"""
    args = clean_db
    if synced:
        args.samizdatmodules = synced
        cmd_sync(args)
    args.samizdatmodules = compared

    with pytest.raises(SystemExit) as exited:
        cmd_diff(args)

    assert exited.value.code == exit_code


@pytest.mark.integration
def test_a_failed_checkpoint_sync_leaves_no_empty_materialized_view(clean_db):
    """
    With checkpoint, each finished object is committed. A materialized view is created empty
    and only then refreshed; committing it before the refresh left it empty for good when a
    later object failed, because the next sync sees it as in step.
    """
    from dbsamizdat.exceptions import DatabaseError

    class Filled(SamizdatMaterializedView):
        sql_template = "${preamble} SELECT 1 AS one ${postamble}"

    class FailsAfterIt(SamizdatView):
        deps_on = {Filled}
        sql_template = "${preamble} SELECT * FROM no_such_table ${postamble}"

    clean_db.txdiscipline = "checkpoint"
    with pytest.raises(DatabaseError):
        cmd_sync(clean_db, [Filled, FailsAfterIt])

    clean_db.txdiscipline = "jumbo"
    with get_cursor(clean_db) as cursor:
        cursor.execute("SELECT ispopulated FROM pg_matviews WHERE matviewname = 'Filled'")
        assert cursor.fetchall() == [(True,)]


@pytest.mark.integration
def test_a_materialized_view_whose_first_refresh_fails_is_not_left_behind(clean_db):
    """
    With checkpoint, a new materialized view is committed only together with its first refresh.
    If that refresh fails, nothing of it may stay: a signed but empty view looks in step to the
    next sync, which would then never fill it.
    """
    from dbsamizdat.exceptions import DatabaseError
    from dbsamizdat.libdb import get_dbstate

    class Unfillable(SamizdatMaterializedView):
        sql_template = "${preamble} SELECT 1 / 0 AS boom ${postamble}"

    clean_db.txdiscipline = "checkpoint"
    with pytest.raises(DatabaseError, match="refresh failed"):
        cmd_sync(clean_db, [Unfillable])

    clean_db.txdiscipline = "jumbo"
    with get_cursor(clean_db) as cursor:
        assert [state.viewname for state in get_dbstate(cursor)] == []


@pytest.mark.integration
def test_api_refresh_with_no_modules_refreshes_imported_views(clean_db, tmp_path):
    """
    Outside Django, `api.sync()` with no modules uses the samizdats the program has imported;
    `api.refresh()` used to refresh nothing in the same situation. It runs in a fresh process,
    because this one has imported test classes whose names clash.
    """
    import os
    import subprocess
    import sys
    from pathlib import Path

    script = tmp_path / "sync_then_refresh.py"
    script.write_text(
        "from dbsamizdat import SamizdatMaterializedView\n"
        "from dbsamizdat.api import refresh, sync\n"
        "from dbsamizdat.runner import ArgType, get_cursor\n"
        "\n"
        "class RefreshStamp(SamizdatMaterializedView):\n"
        '    sql_template = "${preamble} SELECT clock_timestamp() AS made ${postamble}"\n'
        "\n"
        "def made():\n"
        "    with get_cursor(ArgType(txdiscipline='jumbo')) as cursor:\n"
        "        cursor.execute('SELECT made FROM \"RefreshStamp\"')\n"
        "        return cursor.fetchone()[0]\n"
        "\n"
        "sync()\n"
        "before = made()\n"
        "refresh()\n"
        "print(made() > before)\n"
    )
    run = subprocess.run(
        [sys.executable, str(script)],
        check=False,
        cwd=Path(__file__).parent.parent,
        env={**os.environ, "DBURL": clean_db.dburl},
        capture_output=True,
        text=True,
    )

    assert (run.returncode, run.stdout.strip(), run.stderr.strip().splitlines()[-1:]) == (0, "True", [])


@pytest.mark.integration
def test_refresh_with_no_modules_keeps_functions_written_in_other_type_names(clean_db, tmp_path):
    """
    A function's arguments read back from PostgreSQL say "x integer" where the class says
    "x INT". Picking the imported samizdats that are in the database must still keep it, or a
    materialized view that calls it is refused as depending on something missing.
    """
    import os
    import subprocess
    import sys
    from pathlib import Path

    script = tmp_path / "function_dependency.py"
    script.write_text(
        "from dbsamizdat import SamizdatFunction, SamizdatMaterializedView\n"
        "from dbsamizdat.api import refresh, sync\n"
        "\n"
        "class DoubleIt(SamizdatFunction):\n"
        '    function_arguments_signature = "x INT"\n'
        '    sql_template = "${preamble} RETURNS int AS $BODY$ SELECT x * 2 $BODY$ LANGUAGE sql IMMUTABLE;"\n'
        "\n"
        "class UsesDoubleIt(SamizdatMaterializedView):\n"
        "    deps_on = {DoubleIt}\n"
        '    sql_template = """${preamble} SELECT "public"."DoubleIt"(2) AS four ${postamble}"""\n'
        "\n"
        "sync()\n"
        "refresh()\n"
        "refresh(belownodes=[DoubleIt])\n"
        "print('refreshed')\n"
    )
    run = subprocess.run(
        [sys.executable, str(script)],
        check=False,
        cwd=Path(__file__).parent.parent,
        env={**os.environ, "DBURL": clean_db.dburl},
        capture_output=True,
        text=True,
    )

    assert (run.returncode, run.stdout.strip(), run.stderr.strip().splitlines()[-1:]) == (0, "refreshed", [])


@pytest.mark.integration
def test_diff_printdot_and_get_sds_with_no_modules_use_the_imported_samizdats(clean_db, tmp_path):
    """
    Outside Django, an empty module list means "none named", as it does for sync and refresh:
    the samizdats the program has imported. diff, printdot and get_sds used to take it as
    "nothing", so diff called every synced object extra. It runs in a fresh process, because
    this one has imported test classes whose names clash.
    """
    import os
    import subprocess
    import sys
    from pathlib import Path

    script = tmp_path / "diff_after_sync.py"
    script.write_text(
        "from dbsamizdat import SamizdatView\n"
        "from dbsamizdat.api import sync\n"
        "from dbsamizdat.runner import ArgType, cmd_diff, cmd_printdot, get_sds\n"
        "\n"
        "class OnlyView(SamizdatView):\n"
        '    sql_template = "${preamble} SELECT 1 AS one ${postamble}"\n'
        "\n"
        "sync()\n"
        "print([sd.__name__ for sd in get_sds(samizdatmodules=[])])\n"
        "cmd_printdot(ArgType(samizdatmodules=[]))\n"
        "try:\n"
        "    cmd_diff(ArgType(txdiscipline='jumbo', samizdatmodules=[], verbosity=0))\n"
        "except SystemExit as exited:\n"
        "    print('diff exit', exited.code)\n"
    )
    run = subprocess.run(
        [sys.executable, str(script)],
        check=False,
        cwd=Path(__file__).parent.parent,
        env={**os.environ, "DBURL": clean_db.dburl},
        capture_output=True,
        text=True,
    )

    lines = run.stdout.strip().splitlines()
    assert (run.returncode, lines[0], '"OnlyView" [shape=box fillcolor=grey]' in lines, lines[-1]) == (
        0,
        "['OnlyView']",
        True,
        "diff exit 0",
    ), run.stderr


@pytest.mark.integration
def test_api_nuke_with_modules_drops_only_those_modules_samizdats(clean_db, monkeypatch):
    """api.nuke(samizdatmodules=...) used to drop every signed object, whatever module it came from"""
    from dbsamizdat.api import nuke
    from dbsamizdat.libdb import get_dbstate
    from dbsamizdat.runner import get_cursor
    from tests.test_modules.module_with_matview import MatViewInModule

    class ViewOutsideTheModule(SamizdatView):
        sql_template = "${preamble} SELECT 2 AS two ${postamble}"

    cmd_sync(clean_db, [MatViewInModule, ViewOutsideTheModule])

    nuke(clean_db.dburl, samizdatmodules=["tests.test_modules.module_with_matview"])

    with get_cursor(clean_db) as cursor:
        remaining = {s.viewname for s in get_dbstate(cursor) if s.commentcontent is not None}
    assert remaining == {"ViewOutsideTheModule"}
