# How it works

dbsamizdapper does not parse your SQL. It knows three things about each object: the SQL you
wrote, what it depends on (because you said so), and whether the database already holds the
same thing (because it left a signature there). Everything else follows from those.

## The dependency graph

Every samizdat class is a node. `deps_on` adds an edge from another samizdat; `deps_on_unmanaged`
adds one from something dbsamizdapper does not manage, such as a table your ORM owns.

```mermaid
flowchart LR
    users[("users<br/>(table)")]:::unmanaged
    orders[("orders<br/>(table)")]:::unmanaged
    ActiveUsers["ActiveUsers<br/>view"]
    UserOrders["UserOrders<br/>view"]
    Totals[["Totals<br/>materialized view"]]
    users --> ActiveUsers
    users --> UserOrders
    orders --> UserOrders
    ActiveUsers --> Totals
    UserOrders --> Totals
    orders -. "refresh trigger" .-> Totals
    classDef unmanaged fill:#fff3b0,stroke:#b59b00
```

Before anything touches the database the graph is checked, and a problem stops the run:

| Check | Error |
|---|---|
| Two classes would create the same database object | `NameClashError` |
| A `deps_on` entry is not one of the samizdats being synced | `DanglingReferenceError` |
| Something is listed both as a samizdat and as unmanaged | `TypeConfusionError` |
| An object depends on itself, directly or round a loop | `DependencyCycleError` |
| A name is too long for PostgreSQL (63 bytes), not ASCII, or contains `"` | `UnsuitableNameError` |

The graph is then sorted so that every object comes after everything it depends on. That order
is used for creating and for refreshing.

## Signatures: how it knows what it made

Instead of a migrations table, dbsamizdapper puts a JSON comment on each object it creates:

```sql
COMMENT ON VIEW "public"."ActiveUsers" IS
  '{"dbsamizdat": {"version": 1, "created": 1765843200, "definition_hash": "9b1c…"}}';
```

The `definition_hash` is an MD5 of the SQL template and the object's full name (for functions,
of the signature too). It is a fingerprint, not a security measure.

Because the record lives on the object:

- dropping the object drops the record, so there is nothing left to disagree;
- removing or rewriting the comment makes dbsamizdapper forget the object;
- changing the object by hand (`CREATE OR REPLACE …`) goes unnoticed, since only the
  comment is read;
- the JSON shows up in `\d+` in psql and in BI tools that display comments.

`sync` looks at signed objects in **every** schema of the database and drops those its own
modules do not define. So one set of modules owns the whole database: two projects that each run
`sync` against the same database, even in separate schemas, will drop each other's objects.
Give each its own database, or sync them from one place.

## What `sync` does

```mermaid
sequenceDiagram
    autonumber
    participant S as sync
    participant G as Graph
    participant DB as PostgreSQL
    S->>G: load classes, check, sort
    S->>DB: read signed objects (views, matviews, tables, functions, triggers)
    S->>S: compare (schema, name, type, definition hash)
    alt nothing differs
        S-->>S: "No differences, nothing to do."
    else something differs
        loop each object only in the database
            S->>DB: DROP … IF EXISTS … CASCADE
        end
        S->>DB: read signed objects again (cascades may have dropped more)
        loop each object only in the code, in dependency order
            S->>DB: CREATE …
            S->>DB: COMMENT ON … IS '{"dbsamizdat": …}'
        end
        loop each new materialized view
            S->>DB: REFRESH MATERIALIZED VIEW …
        end
    end
```

A changed definition has a new hash, so it shows up on both sides: the old object is dropped and
the new one created. `CASCADE` takes dependent objects with it; the second read notices they are
gone and they are created again from the code. The cost is that a change to an object near the
bottom of a stack of materialized views rebuilds and refreshes the whole stack.

## Transactions

Every action runs inside a savepoint. How the whole run is committed depends on the
transaction discipline:

| Discipline | Commits | Use it for |
|---|---|---|
| `jumbo` | once, at the end | all or nothing; the default for the Python API and for the Django `migrate` hooks |
| `checkpoint` | after each object is created, signed and, for a materialized view, refreshed | long runs where partial progress is useful; the default for `dbsamizdat` and `manage.py dbsamizdat` |
| `dryrun` | never (rolls back at the end) | seeing what would happen |

`checkpoint` never commits an object before it is signed and, for a materialized view, populated.
A failure part-way therefore leaves only finished objects behind; the next `sync` creates the rest.

## What it does not do

- It does not read your SQL, so it cannot find dependencies for you. Undeclared dependencies
  work until the day the creation order happens to be wrong.
- It does not look after data. A [SamizdatTable](guide/defining-objects.md#tables) whose
  definition changes is dropped and created again, empty.
- It does not notice objects changed behind its back.
