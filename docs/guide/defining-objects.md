# Defining objects

Every database object is a class that inherits from one of these. The class is never
instantiated; its attributes are the definition.

| Class | Creates | `${preamble}` becomes |
|---|---|---|
| `SamizdatView` | a view | `CREATE VIEW "schema"."name" AS` |
| `SamizdatMaterializedView` | a materialized view | `CREATE MATERIALIZED VIEW "schema"."name" AS` |
| `SamizdatTable` | a table | `CREATE [UNLOGGED] TABLE "schema"."name"` |
| `SamizdatFunction` | a function | `CREATE FUNCTION "schema"."name"(arguments)` |
| `SamizdatTrigger` | a trigger on a table | `CREATE TRIGGER "name" <condition> ON "schema"."table"` |

With Django there are also `SamizdatQuerySet`, `SamizdatMaterializedQuerySet`, `SamizdatModel`
and `SamizdatMaterializedModel`, which build the SQL from a queryset; see [Django](django.md).

## The SQL template

`sql_template` is the one attribute every class needs. It is a
[`string.Template`](https://docs.python.org/3/library/string.html#template-strings): `${preamble}`
stands for the `CREATE …` head, `${postamble}` for whatever has to follow the query, and
`${samizdatname}` for the object's own quoted name. [Template variables](../reference/template-variables.md)
has the full table.

```python
class OpenOrders(SamizdatView):
    sql_template = """
        ${preamble}
        SELECT * FROM orders WHERE closed_at IS NULL
        ${postamble}
    """
```

!!! warning "`$$` means `$`"
    In a `string.Template`, `$$` is an escaped `$`. PostgreSQL's anonymous dollar quote `$$`
    therefore reaches the database as a single `$`. Use a named tag such as `$BODY$` instead.

Anything after `${postamble}` is passed through unchanged. That is the place for an index on a
materialized view, which then lives and dies with the view:

```python
class DailyTotals(SamizdatMaterializedView):
    sql_template = """
        ${preamble}
        SELECT date_trunc('day', placed_at) AS day, sum(amount) AS total
        FROM orders GROUP BY 1
        ${postamble};
        CREATE UNIQUE INDEX ON ${samizdatname} (day);
    """
```

To build the template in Python, use an f-string (double the braces of the placeholders) or make
`sql_template` a classmethod that returns the string.

## Names and schemas

| Attribute | Default | Meaning |
|---|---|---|
| `schema` | `"public"` | The PostgreSQL schema the object goes in. The schema must already exist. |
| `object_name` | the class name | The object's name in the database. Functions use `function_name` instead. |

Names are always quoted, so they keep their case: `class OpenOrders` becomes `"public"."OpenOrders"`,
and SQL has to say `"OpenOrders"`, not `OpenOrders`. To avoid quoting by hand, interpolate
`OpenOrders.db_object_identity()` into the SQL that reads from it.

## Dependencies

dbsamizdapper does not read your SQL, so you tell it what each object reads from.

`deps_on`
:   Other samizdats this one depends on. They are created first, and dropping them drops this
    one too (`CASCADE`), after which `sync` recreates it.

`deps_on_unmanaged`
:   Database objects dbsamizdapper does not manage, typically tables. They appear in the
    graph, and `refresh --belownodes` uses them to find what to refresh.

Both are sets. Each entry can be written several ways, from best to worst:

```python
class Report(SamizdatView):
    deps_on = {
        OpenOrders,  # the class itself (preferred)
        ("reports", "DailyTotals"),  # (schema, name)
        ("public", "order_total", "order_id integer"),  # (schema, name, arguments) for a function
        "SomeView",  # a bare name, read as ("public", name)
    }
    deps_on_unmanaged = {"orders", ("billing", "invoices")}
```

A class reference is checked by Python and survives renames; the tuple and string forms are only
resolved when the graph is built. A Django model class also works in `deps_on_unmanaged`; its
`db_table` is used.

!!! note "A set of strings is not a tuple"
    `deps_on_unmanaged = {"billing", "invoices"}` declares two tables, `public.billing` and
    `public.invoices`. For one table in another schema, write `{("billing", "invoices")}`.

## Views

`SamizdatView` is the simplest case: `${preamble}` then a `SELECT`, then `${postamble}` (empty
for a view, but keep it so the class can become a materialized view by changing its base class).

## Materialized views

`SamizdatMaterializedView` is created `WITH NO DATA` (that is what `${postamble}` holds) and
refreshed straight after creation. It has two extra attributes, covered in
[Materialized views](materialized-views.md):

| Attribute | Default | Meaning |
|---|---|---|
| `refresh_concurrently` | `False` | Refresh with `CONCURRENTLY` (except the first refresh after creation). Needs a unique index. |
| `refresh_triggers` | `set()` | Tables whose changes refresh this view automatically. |
| `refresh_unique_columns` | `()` | With `refresh_concurrently`, the columns of the unique index it needs; dbsamizdat creates it. |

## Tables

`SamizdatTable` creates a table. `${preamble}` has no `AS`, so the template continues with the
column list:

```python
class ImportBatch(SamizdatTable):
    unlogged = True  # CREATE UNLOGGED TABLE: faster, not crash-safe, not replicated
    sql_template = """
        ${preamble}
        (id serial PRIMARY KEY, loaded_at timestamptz DEFAULT now(), payload jsonb)
    """
```

!!! danger "Changing a table's definition empties it"
    A changed template is a new definition, so `sync` drops the old table (with `CASCADE`) and
    creates the new one. Use samizdat tables for scratch and cache data that can be rebuilt,
    not for anything you need to keep.

## Indexes

`SamizdatIndex` creates an index on `on_table`, in that table's schema. `${preamble}` holds
`CREATE [UNIQUE] INDEX "name" ON table USING method`, so the template continues with the columns
and any `WHERE`:

```python
class OrdersByCustomer(SamizdatIndex):
    on_table = "orders"
    unique = False  # True for CREATE UNIQUE INDEX
    method = "btree"  # or gin, gist, brin, hash
    sql_template = "${preamble} (customer_id, placed_at) WHERE cancelled_at IS NULL"
```

For an index on another samizdat, set `on_table` to that class and list it in `deps_on`, so the
index is created after it. Only indexes that dbsamizdat created are touched: primary keys and
indexes made by hand or by migrations are left alone.

!!! warning "Rebuilding an index has the costs of DROP INDEX and CREATE INDEX"
    A changed definition (template, `unique`, `method` or `on_table`) drops the index with
    `CASCADE`, which also drops any foreign key that relies on a unique index, and creates it
    again, which blocks writes to the table while it builds. In a Django project, a `migrate`
    that has migrations to run drops and recreates all samizdats, indexes on Django tables
    included, unless `DBSAMIZDAT_SMART_MIGRATIONS` is on and none of the migrations uses
    `RunSQL` or `RunPython`.

## Functions and triggers

These have their own page: [Functions and triggers](functions-and-triggers.md).

## Checking a definition without a database

Every class can show the SQL it would run:

```pycon
>>> OpenOrders.create()
'\n        CREATE VIEW "public"."OpenOrders" AS \n        SELECT * FROM orders WHERE closed_at IS NULL\n        \n    '
>>> OpenOrders.drop(if_exists=True)
'DROP VIEW IF EXISTS "public"."OpenOrders" CASCADE;'
>>> str(OpenOrders), OpenOrders.db_object_identity()
('OpenOrders', '"public"."OpenOrders"')
```
