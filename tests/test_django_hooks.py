"""
The Django side as a project uses it: `migrate`, the management command and `django_api`.

The sample app's `dbsamizdat_defs` (ExampleTable, AView, ViewOnTable) is what autodiscovery finds.
"""

import pytest

pytest.importorskip("django")

from django.db.migrations import RunSQL

SAMPLE_APP_OBJECTS = ["AView", "ExampleTable", "ViewOnTable"]


def signed_objects() -> list[str]:
    """Names of the objects in the database that carry a dbsamizdat signature"""
    from django.db import connection

    from dbsamizdat.libdb import get_dbstate

    with connection.cursor() as cursor:
        return sorted(state.viewname for state in get_dbstate(cursor))


def a_migration(*operations):
    from django.db.migrations import Migration

    migration = Migration("0001_test", "contenttypes")
    migration.operations = list(operations)
    return migration


def add_a_field_to_content_types():
    from django.db import models
    from django.db.migrations import AddField

    return AddField(model_name="contenttype", name="extra", field=models.IntegerField(null=True))


pytestmark = [pytest.mark.django, pytest.mark.integration]


def test_migrate_creates_the_samizdats(django_setup, clean_db):
    from django.core.management import call_command

    call_command("migrate", verbosity=0, interactive=False)

    assert signed_objects() == SAMPLE_APP_OBJECTS


def test_pre_migrate_drops_the_samizdats_when_there_are_migrations_to_run(django_setup, clean_db):
    from django.apps import apps

    from dbsamizdat.apps import premigrate_handler
    from dbsamizdat.django_api import sync

    sync()
    assert signed_objects() == SAMPLE_APP_OBJECTS

    premigrate_handler(None, plan=[], using="default", apps=apps, verbosity=0)
    assert signed_objects() == SAMPLE_APP_OBJECTS, "nothing to migrate, so nothing to drop"

    plan = [(a_migration(add_a_field_to_content_types()), False)]
    premigrate_handler(None, plan=plan, using="other", apps=apps, verbosity=0)
    assert signed_objects() == SAMPLE_APP_OBJECTS, "only the default connection is handled"

    premigrate_handler(None, plan=plan, using="default", apps=apps, verbosity=0)
    assert signed_objects() == []


@pytest.fixture
def smart_migrations(monkeypatch, django_setup):
    """
    Smart migrations with two views, one reading the content types table and one not.
    """
    import dbsamizdat.apps
    import dbsamizdat.runner.helpers
    from dbsamizdat import SamizdatView

    class ReadsContentTypes(SamizdatView):
        deps_on_unmanaged = {"django_content_type"}
        sql_template = "${preamble} SELECT app_label FROM django_content_type ${postamble}"

    class BuiltOnIt(SamizdatView):
        deps_on = {ReadsContentTypes}
        sql_template = f"${{preamble}} SELECT * FROM {ReadsContentTypes.db_object_identity()} ${{postamble}}"

    class Unrelated(SamizdatView):
        sql_template = "${preamble} SELECT 1 AS one ${postamble}"

    samizdats = [ReadsContentTypes, BuiltOnIt, Unrelated]
    monkeypatch.setattr(dbsamizdat.apps, "SMART_MIGRATIONS", True)
    monkeypatch.setattr(dbsamizdat.runner.helpers, "autodiscover_samizdats", lambda: samizdats)
    return samizdats


def test_smart_migrations_drop_only_what_reads_the_migrated_tables(smart_migrations, clean_db):
    from django.apps import apps

    from dbsamizdat.apps import premigrate_handler
    from dbsamizdat.runner import ArgType, cmd_sync

    cmd_sync(ArgType(in_django=True, dbconn="default", txdiscipline="jumbo", verbosity=0), smart_migrations)
    assert signed_objects() == ["BuiltOnIt", "ReadsContentTypes", "Unrelated"]

    plan = [(a_migration(add_a_field_to_content_types()), False)]
    premigrate_handler(None, plan=plan, using="default", apps=apps, verbosity=0)

    assert signed_objects() == ["Unrelated"]


@pytest.mark.parametrize(
    ("why", "plan"),
    [
        ("a reversed migration", [(a_migration(add_a_field_to_content_types()), True)]),
        ("raw SQL", [(a_migration(RunSQL("SELECT 1")), False)]),
    ],
)
def test_smart_migrations_drop_everything_when_they_cannot_tell(smart_migrations, clean_db, why, plan):
    from django.apps import apps

    from dbsamizdat.apps import premigrate_handler
    from dbsamizdat.runner import ArgType, cmd_sync

    cmd_sync(ArgType(in_django=True, dbconn="default", txdiscipline="jumbo", verbosity=0), smart_migrations)

    premigrate_handler(None, plan=plan, using="default", apps=apps, verbosity=0)

    assert signed_objects() == [], why


def test_smart_migrations_drop_everything_when_the_database_is_out_of_step(smart_migrations, clean_db):
    from django.apps import apps

    from dbsamizdat.apps import premigrate_handler
    from dbsamizdat.runner import ArgType, cmd_sync

    cmd_sync(ArgType(in_django=True, dbconn="default", txdiscipline="jumbo", verbosity=0), smart_migrations[:2])

    plan = [(a_migration(add_a_field_to_content_types()), False)]
    premigrate_handler(None, plan=plan, using="default", apps=apps, verbosity=0)

    assert signed_objects() == []


def test_smart_migrations_compare_the_database_with_the_apps_samizdats(django_setup, clean_db, monkeypatch):
    """
    The smart pre-migrate check must look at what post-migrate syncs: the apps' samizdats. It
    used to look at every class the program had imported, so a class outside the apps could stop
    the migration with a name clash, or make the database look out of step and drop everything.
    """
    from django.apps import apps

    import dbsamizdat.apps
    from dbsamizdat import SamizdatView
    from dbsamizdat.apps import premigrate_handler
    from dbsamizdat.django_api import sync

    class ImportedButNotInAnApp(SamizdatView):
        sql_template = "${preamble} SELECT 1 AS one ${postamble}"

    sync()
    monkeypatch.setattr(dbsamizdat.apps, "SMART_MIGRATIONS", True)

    plan = [(a_migration(add_a_field_to_content_types()), False)]
    premigrate_handler(None, plan=plan, using="default", apps=apps, verbosity=0)

    assert signed_objects() == SAMPLE_APP_OBJECTS


def test_tables_affected_by_reads_the_migration_plan(django_setup):
    from django.apps import apps
    from django.db.migrations import RunPython

    from dbsamizdat.apps import tables_affected_by
    from dbsamizdat.samtypes import FQTuple

    content_types = FQTuple(schema="public", object_name="django_content_type")

    assert tables_affected_by(apps, [(a_migration(add_a_field_to_content_types()), False)]) == (
        False,
        {content_types},
    )
    assert tables_affected_by(apps, [(a_migration(RunPython(lambda *a: None)), False)]) == (True, set())
    assert tables_affected_by(apps, [(a_migration(add_a_field_to_content_types()), True)]) == (True, set())


def test_management_command_sync_diff_and_nuke(django_setup, clean_db, capsys):
    from django.core.management import call_command

    call_command("dbsamizdat", "sync", verbosity=0)
    assert signed_objects() == SAMPLE_APP_OBJECTS

    with pytest.raises(SystemExit) as exited:
        call_command("dbsamizdat", "diff", verbosity=0)
    assert exited.value.code == 0

    call_command("dbsamizdat", "nuke", verbosity=0)
    assert signed_objects() == []

    with pytest.raises(SystemExit) as exited:
        call_command("dbsamizdat", "diff", verbosity=0)
    assert exited.value.code == 102


def test_management_command_reports_a_samizdat_error_and_exits(django_setup, clean_db, monkeypatch):
    from django.core.management import call_command

    import dbsamizdat.runner.helpers
    from dbsamizdat import SamizdatView

    class Loop(SamizdatView):
        deps_on = {"Loop"}
        sql_template = "${preamble} SELECT 1 ${postamble}"

    monkeypatch.setattr(dbsamizdat.runner.helpers, "autodiscover_samizdats", lambda: [Loop])

    with pytest.raises(SystemExit) as exited:
        call_command("dbsamizdat", "sync", verbosity=0)

    assert exited.value.code == "\n\n\nFATAL: Loop : Self-referential dependency"


def test_django_api_sync_refresh_and_nuke(django_setup, clean_db):
    from django.db import connection

    from dbsamizdat.django_api import nuke, refresh, sync

    sync(samizdatmodules=("tests.test_modules.module_with_matview",))
    assert signed_objects() == ["MatViewInModule"]

    with connection.cursor() as cursor:
        cursor.execute("SELECT ispopulated FROM pg_matviews WHERE matviewname = %s", ["MatViewInModule"])
        assert cursor.fetchone() == (True,)
        cursor.execute('REFRESH MATERIALIZED VIEW "MatViewInModule" WITH NO DATA')

    refresh(samizdatmodules=("tests.test_modules.module_with_matview",))
    with connection.cursor() as cursor:
        cursor.execute("SELECT ispopulated FROM pg_matviews WHERE matviewname = %s", ["MatViewInModule"])
        assert cursor.fetchone() == (True,)

    nuke()
    assert signed_objects() == []


def test_django_api_nuke_with_modules_drops_only_those_modules_samizdats(django_setup, clean_db):
    from dbsamizdat import SamizdatView
    from dbsamizdat.django_api import nuke
    from dbsamizdat.runner import cmd_sync
    from tests.test_modules.module_with_matview import MatViewInModule

    class DjangoViewOutsideTheModule(SamizdatView):
        sql_template = "${preamble} SELECT 2 AS two ${postamble}"

    cmd_sync(clean_db, [MatViewInModule, DjangoViewOutsideTheModule])

    nuke(samizdatmodules=("tests.test_modules.module_with_matview",))

    assert signed_objects() == ["DjangoViewOutsideTheModule"]


def test_management_command_refresh_below_a_table_finds_the_apps_samizdats(django_setup, clean_db, tmp_path):
    """
    `refresh --belownodes` must load the apps' dbsamizdat_defs itself. In a fresh process
    (as `manage.py` is) nothing else has imported them, and it failed with "Unknown rootnodes".
    """
    import os
    import subprocess
    import sys
    from pathlib import Path

    from dbsamizdat.django_api import sync

    sync()
    script = tmp_path / "refresh_below.py"
    script.write_text(
        "import os, django\n"
        "from django.conf import settings\n"
        "settings.configure(DATABASES={'default': {'ENGINE': 'django.db.backends.postgresql',\n"
        "    'NAME': 'postgres', 'USER': 'postgres', 'HOST': 'localhost', 'PORT': os.environ['DB_PORT']}},\n"
        "    INSTALLED_APPS=['django.contrib.contenttypes', 'dbsamizdat', 'sample_app'])\n"
        "django.setup()\n"
        "from django.core.management import call_command\n"
        "call_command('dbsamizdat', '-v', '0', 'refresh', '--belownodes', 'ExampleTable')\n"
    )
    env = {**os.environ, "DB_PORT": os.environ.get("DB_PORT", "5418")}
    run = subprocess.run(
        [sys.executable, str(script)],
        check=False,
        cwd=Path(__file__).parent.parent,
        env=env,
        capture_output=True,
        text=True,
    )

    assert (run.returncode, run.stderr.strip().splitlines()[-1:]) == (0, [])
