# Django

## Set up

```console
$ uv add "dbsamizdapper[django]"
```

```python title="settings.py"
INSTALLED_APPS = [
    # ...
    "dbsamizdat",
]
```

Put samizdat classes in a module called `dbsamizdat_defs` in any installed app. Like
`models.py`, it is found automatically, and an error while importing it stops the command.

```python title="shop/dbsamizdat_defs.py"
from dbsamizdat import SamizdatView

from .models import Order


class OpenOrders(SamizdatView):
    deps_on_unmanaged = {Order}
    sql_template = f"""
        ${{preamble}}
        SELECT * FROM "{Order._meta.db_table}" WHERE closed_at IS NULL
        ${{postamble}}
    """
```

That is all: `./manage.py migrate` now creates and updates your views.

## What happens on `migrate`

Django's migrations do not know about your views, and a view that reads a column stops a
migration from dropping that column. So dbsamizdapper gets out of the way first and puts
everything back afterwards:

```mermaid
sequenceDiagram
    participant M as manage.py migrate
    participant D as dbsamizdat
    participant DB as PostgreSQL
    M->>D: pre_migrate (only if there are migrations to run)
    D->>DB: drop every signed object (nuke)
    M->>DB: run migrations
    M->>D: post_migrate (always)
    D->>DB: sync: create, sign, refresh
```

Only the `default` database connection takes part.

### `DBSAMIZDAT_SMART_MIGRATIONS`

Dropping everything is safe but can be slow when materialized views are expensive to rebuild.
With `DBSAMIZDAT_SMART_MIGRATIONS = True`, dbsamizdapper reads the migration plan and drops only
the objects that depend on tables the migrations touch. It still drops everything when:

- the database is not in step with the code to begin with;
- a migration is being reversed;
- a migration contains `RunSQL` or `RunPython`, which could touch anything.

It relies on parts of Django that are not public API, so treat it as experimental.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `DBSAMIZDAT_MODULES` | `[]` | Extra modules to load samizdats from, besides each app's `dbsamizdat_defs`. |
| `DBSAMIZDAT_SMART_MIGRATIONS` | `False` | See above. |

## The management command

`./manage.py dbsamizdat` takes the same commands as the [command line](../reference/cli.md), but
uses Django's database connection and finds the modules itself:

```console
$ ./manage.py dbsamizdat sync
$ ./manage.py dbsamizdat diff
$ ./manage.py dbsamizdat refresh --belownodes shop_order
$ ./manage.py dbsamizdat printdot | dot -Tsvg > graph.svg
$ ./manage.py dbsamizdat nuke
```

`sync`, `refresh`, `diff` and `nuke` take an optional database alias
(`./manage.py dbsamizdat sync replica`), and `sync`, `refresh` and `nuke` take `--txdiscipline`. Each action and its
SQL are printed as they run; `./manage.py dbsamizdat -v 0 sync` (with `-v 0` before the
subcommand) keeps it quiet.

## From Python

Use `dbsamizdat.django_api`, which works on a Django connection alias:

```python
from dbsamizdat.django_api import refresh

refresh(belownodes=["shop_order"])  # e.g. from a post_save handler or a task
```

See [Python API](../reference/python-api.md).

## Models that read from a view

Point an unmanaged model at the view:

```python
from django.db import models

from .dbsamizdat_defs import OpenOrders


class OpenOrder(models.Model):
    customer = models.ForeignKey("Customer", on_delete=models.DO_NOTHING)
    amount = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        managed = False
        db_table = OpenOrders.get_name()
```

## Views from querysets

`SamizdatQuerySet` and `SamizdatMaterializedQuerySet` turn a queryset into the view's `SELECT`:

```python
from dbsamizdat import SamizdatMaterializedQuerySet

from .models import Order


class BigOrders(SamizdatMaterializedQuerySet):
    deps_on_unmanaged = {Order}
    queryset = Order.objects.filter(amount__gte=1000).values("id", "customer_id", "amount")
```

The SQL is generated through Django's database connection, so the database settings must be
configured when the class's SQL is needed.

`SamizdatModel` and `SamizdatMaterializedModel` go one step further: given an unmanaged `model`
and a `queryset`, the view takes the model's `db_table` as its name, selects the model's fields
from the queryset, and adds an `id` column numbered with `ROW_NUMBER()` so the admin can show it.

```python
from dbsamizdat import SamizdatMaterializedModel


class CustomerTotalsView(SamizdatMaterializedModel):
    model = CustomerTotal  # managed = False, db_table = "shop_customer_totals"
    queryset = Order.objects.values("customer_id").annotate(total=Sum("amount"))
```

!!! note
    The added `id` clashes with a model's own `id`, so the queryset must be a `.values(…)`
    queryset that does not already select `id`.
