# dbsamizdapper

*The blissfully naive PostgreSQL database object manager.*

dbsamizdapper keeps the SQL that lives **inside** your database (views, materialized views,
functions, triggers and the odd table) in your Python code base, as plain classes. One command
then makes the database match the code.

```python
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

```mermaid
flowchart LR
    code["Your classes<br/>(myapp.views)"] --> graph["Dependency graph<br/>checked for cycles<br/>and dangling references"]
    db[("PostgreSQL<br/>objects signed<br/>by dbsamizdat")] --> diff
    graph --> diff{"Compare<br/>definition hashes"}
    diff -- "only in the database" --> drop["DROP … CASCADE"]
    diff -- "only in the code" --> create["CREATE, in dependency order,<br/>then sign with a COMMENT"]
    create --> refresh["REFRESH new<br/>materialized views"]
```

## Why

- **SQL you can review.** Views and functions are versioned with the rest of the code, not
  left behind as database state that only exists on one server.
- **Stacks of views without the pain.** Declare what depends on what; dbsamizdapper creates
  objects in the right order and rebuilds what a change affects.
- **Materialized views that stay fresh.** Refresh them in dependency order on command, or let
  generated triggers refresh them whenever their base tables change.
- **Plays well with Django.** Add the app, put classes in `dbsamizdat_defs.py`, and `migrate`
  takes care of the rest.
- **Nothing to install in the database.** State is a JSON comment on each object it manages:
  drop the object and its record goes with it.

## Where next

<div class="grid cards" markdown>

- **[Getting started](getting-started.md)**: install, write a first view, sync it.
- **[How it works](how-it-works.md)**: the dependency graph, signatures and what `sync` does.
- **[Guide](guide/defining-objects.md)**: every kind of object, dependencies and schemas.
- **[Django](guide/django.md)**: migrations, autodiscovery and querysets as views.
- **[Reference](reference/cli.md)**: the command line, Python API and class attributes.

</div>

## Requirements

| | Supported |
|---|---|
| Python | 3.13, 3.14, 3.15 |
| PostgreSQL | 15, 16, 17, 18, 19 |
| Django (optional) | 5.2 LTS and later |
| Driver | psycopg 3 (`dbsamizdapper[psycopg3]`) or psycopg2 |

dbsamizdapper is a fork of [DBSamizdat](https://git.sr.ht/~nullenenenen/DBSamizdat/) by
nullenenenen; see [History and credits](history.md).
