# dbsamizdapper

*The blissfully naive PostgreSQL database object manager.*

Keep the SQL that lives inside your database (views, materialized views, functions, triggers)
in your Python code as plain classes, and make the database match with one command. A fork of
[DBSamizdat](https://git.sr.ht/~nullenenenen/DBSamizdat/), with Django integration.

**Documentation:** in [`docs/`](docs/); `just docs` serves it as a site.

```console
$ pip install "dbsamizdapper[psycopg3]"
```

```python
# myapp/views.py
from dbsamizdat import SamizdatMaterializedView, SamizdatView


class ActiveUsers(SamizdatView):
    deps_on_unmanaged = {"users"}
    sql_template = """
        ${preamble}
        SELECT id, name FROM users WHERE active
        ${postamble}
    """


class ActiveUserCount(SamizdatMaterializedView):
    deps_on = {ActiveUsers}
    sql_template = f"""
        ${{preamble}}
        SELECT count(*) AS n FROM {ActiveUsers.db_object_identity()}
        ${{postamble}}
    """
```

```console
$ dbsamizdat sync postgresql:///mydb myapp.views
```

Supports Python 3.13+, PostgreSQL 15–19 and, optionally, Django 5.2+.

## Development

```console
$ just sync    # install everything with uv
$ just test    # tests against PostgreSQL 18 in a container
$ just ci      # ruff and ty
```

See [Development](docs/development.md) for the test matrix, mutation testing and releases.

## Licence

GPL-3.0. Based on DBSamizdat by nullenenenen.
