# Materialized views

A materialized view stores its result, so reading it is fast and the result goes stale as its
source data changes. dbsamizdapper gives you three ways to bring it up to date.

```mermaid
flowchart TD
    change["Source table changes"] --> how{"How should the<br/>view catch up?"}
    how -- "in the same transaction" --> trig["refresh_triggers<br/>(generated triggers)"]
    how -- "soon, without slowing the write" --> sig["Django signal or task queue<br/>calls refresh(belownodes=…)"]
    how -- "on a schedule" --> cron["cron / scheduled job<br/>runs dbsamizdat refresh"]
```

## Refreshing on command

```console
$ dbsamizdat refresh postgresql:///mydb myapp.views
$ dbsamizdat refresh postgresql:///mydb myapp.views --belownodes orders
```

Materialized views are refreshed in dependency order, so a view built on another is refreshed
after it. `--belownodes` (or `belownodes=` in the Python API) limits the refresh to views that
depend, directly or through other views, on the objects named, usually the tables that changed.
That only works if those tables are listed in `deps_on_unmanaged`. Views that exist in the code
but have not been synced yet are skipped.

```python
from dbsamizdat.api import refresh

refresh("postgresql:///mydb", samizdatmodules=["myapp.views"], belownodes=["orders"])
```

## Refreshing automatically: `refresh_triggers`

List the tables whose changes should refresh the view:

```python
class OrderTotals(SamizdatMaterializedView):
    deps_on_unmanaged = {"orders"}
    refresh_triggers = {"orders"}
    sql_template = """
        ${preamble}
        SELECT customer_id, sum(amount) AS total FROM orders GROUP BY customer_id
        ${postamble}
    """
```

For this, `sync` also creates:

- a trigger function `"public"."OrderTotals_refresh"()` that runs `REFRESH MATERIALIZED VIEW`;
- a statement-level trigger on each listed table, `AFTER UPDATE OR INSERT OR DELETE OR TRUNCATE`,
  named `t00001_0_autorefresh`, `t00001_1_autorefresh` and so on.

```mermaid
flowchart LR
    orders[("orders")] -- "t00001_0_autorefresh" --> fn(["OrderTotals_refresh()"]) --> mv[["OrderTotals"]]
```

PostgreSQL fires a table's triggers in name order. The first number counts materialized views in
dependency order across the whole sync, so when two views are refreshed by the same table, the one
the other is built on is refreshed first. The second number counts the tables of one view.

The refresh happens inside the writing transaction: readers always see a view that agrees with
its tables, and every write waits for the refresh. That suits small views on tables that change
rarely. For big views or busy tables, refresh from a task queue or on a schedule instead.

## Not locking out readers: `refresh_concurrently`

A plain refresh locks the view against reads until it finishes. With
`refresh_concurrently = True`, refreshes use `REFRESH MATERIALIZED VIEW CONCURRENTLY`, which lets
readers carry on. PostgreSQL requires a unique index on the view for that, and does not allow it
on a view that has never been populated, so the first refresh after `sync` creates the view is
always a plain one.

Name the columns that identify a row in `refresh_unique_columns`, and (with `refresh_concurrently`
on) dbsamizdat creates that
unique index for you (as `DailyTotals_uidx`) and recreates it whenever the view is rebuilt:

```python
class DailyTotals(SamizdatMaterializedView):
    refresh_concurrently = True
    refresh_unique_columns = ("day",)
    sql_template = """
        ${preamble}
        SELECT date_trunc('day', placed_at) AS day, sum(amount) AS total FROM orders GROUP BY 1
        ${postamble}
    """
```

Writing `CREATE UNIQUE INDEX ON ${samizdatname} (day);` after `${postamble}` in the template
works too.
