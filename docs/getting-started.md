# Getting started

## Install

=== "uv"

    ```console
    $ uv add "dbsamizdapper[psycopg3]"
    ```

=== "pip"

    ```console
    $ pip install "dbsamizdapper[psycopg3]"
    ```

The `psycopg3` extra installs the database driver. If your project already has `psycopg2`,
leave the extra out: dbsamizdapper uses psycopg 3 when it is installed and psycopg2 otherwise.
For Django projects see [Django](guide/django.md); there the extra is `django`.

## Write a first view

Put samizdat classes in any module. Each class is one database object.

```python title="myapp/views.py"
from dbsamizdat import SamizdatView


class Greeting(SamizdatView):
    sql_template = """
        ${preamble}
        SELECT format('Hello, %s!', current_user) AS greeting
        ${postamble}
    """
```

`${preamble}` becomes `CREATE VIEW "public"."Greeting" AS`, and `${postamble}` is empty for a
plain view. You write the part in between. [Template variables](reference/template-variables.md)
lists what each placeholder becomes for each kind of object.

## Sync it

=== "Command line"

    ```console
    $ dbsamizdat sync postgresql:///mydb myapp.views
    ```

    The module is imported for you; list as many as you like.

=== "Python"

    ```python
    from dbsamizdat.api import sync

    sync("postgresql:///mydb", samizdatmodules=["myapp.views"])
    ```

Run it again and it says there is nothing to do. Drop the view by hand and `sync` puts it back.
Change the SQL and `sync` replaces it, along with everything that depends on it.

```console
$ psql mydb -c 'SELECT * FROM "Greeting"'
     greeting
------------------
 Hello, postgres!
```

## Build on it

Views that read from other views say so in `deps_on`, so they are created in the right
order and rebuilt when what they read from changes. Tables that dbsamizdapper does not manage
go in `deps_on_unmanaged`.

```python title="myapp/views.py"
from dbsamizdat import SamizdatMaterializedView, SamizdatView


class Greeting(SamizdatView):
    sql_template = """
        ${preamble}
        SELECT format('Hello, %s!', current_user) AS greeting
        ${postamble}
    """


class GreetingLog(SamizdatMaterializedView):
    deps_on = {Greeting}
    sql_template = f"""
        ${{preamble}}
        SELECT now() AS greeted_at, greeting FROM {Greeting.db_object_identity()}
        ${{postamble}}
    """
```

The f-string lets the materialized view name the view through its class, so a rename cannot
leave a stale name behind. In an f-string the template placeholders need doubled braces.

## See the difference, then refresh

```console
$ dbsamizdat diff postgresql:///mydb myapp.views      # exit code says which side differs
$ dbsamizdat refresh postgresql:///mydb myapp.views   # refresh materialized views in order
$ dbsamizdat printdot myapp.views | dot -Tsvg > graph.svg
```

## Connection strings

Any [libpq connection string](https://www.postgresql.org/docs/current/libpq-connect.html#LIBPQ-CONNSTRING)
works, for example `postgresql:///mydb`, `postgresql://user@host:5432/mydb` or
`host=db dbname=mydb`. The Python API also reads `DBURL` from the environment (and from a `.env`
file, if `python-dotenv` is installed) when you do not pass one.
