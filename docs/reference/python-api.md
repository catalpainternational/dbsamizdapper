# Python API

Two modules wrap the commands for use from Python. Both default to the `jumbo` transaction
discipline and log through the `dbsamizdat.runner.helpers` logger instead of printing.

## `dbsamizdat.api`

For use without Django. Each function opens its own connection with psycopg 3 or psycopg2.

```python
from dbsamizdat.api import nuke, refresh, sync
from dbsamizdat.runner import txstyle

sync("postgresql:///mydb", samizdatmodules=["myapp.views"])
refresh("postgresql:///mydb", samizdatmodules=["myapp.views"], belownodes=["orders"])
nuke("postgresql:///mydb", transaction_style=txstyle.DRYRUN)
```

`sync(dburl=None, transaction_style=txstyle.JUMBO, samizdatmodules=None)`
:   Make the database match the code. Without `samizdatmodules`, every samizdat class that has
    been imported so far is used.

`refresh(dburl=None, transaction_style=txstyle.JUMBO, belownodes=(), samizdatmodules=None)`
:   Refresh materialized views in dependency order. `belownodes` takes names, tuples or classes.
    Without `samizdatmodules`, as with `sync`, every samizdat class imported so far is used; only
    views that exist in the database are refreshed.

`nuke(dburl=None, transaction_style=txstyle.JUMBO, samizdatmodules=None)`
:   Drop every signed object in the database. With `samizdatmodules`, drop only the samizdats
    defined in or imported into those modules; anything that depends on them is dropped too (`CASCADE`).

`dburl` falls back to the `DBURL` environment variable, read each time a function is called.
To keep it in a `.env` file, load that file yourself first, for example with `python-dotenv`'s
`load_dotenv()`.

## `dbsamizdat.django_api`

The same three functions for Django, working on a connection alias instead of a URL and
finding samizdats the way the management command does.

```python
from dbsamizdat.django_api import refresh

refresh(belownodes=["shop_order"])
```

`sync(dbconn="default", transaction_style=txstyle.JUMBO, samizdatmodules=())`
:

`refresh(dbconn="default", transaction_style=txstyle.JUMBO, belownodes=(), samizdatmodules=())`
:

`nuke(dbconn="default", transaction_style=txstyle.JUMBO, samizdatmodules=())`
:   With no `samizdatmodules`, `sync` and `refresh` autodiscover samizdats from
    `dbsamizdat_defs` modules and `DBSAMIZDAT_MODULES`, and `nuke` drops every signed object.
    With `samizdatmodules`, each works on the samizdats defined in or imported into those modules.

## Lower level

`dbsamizdat.runner` exposes the commands themselves (`cmd_sync`, `cmd_refresh`, `cmd_diff`,
`cmd_nuke`, `cmd_printdot`), which take an `ArgType` namespace, and `get_cursor(args)`, a context
manager that opens a cursor and applies the transaction discipline. `cmd_sync(args, [ClassA, ClassB])`
syncs an explicit list of classes, which is handy in tests:

```python
from dbsamizdat.runner import ArgType, cmd_sync

cmd_sync(ArgType(dburl="postgresql:///test", txdiscipline="jumbo"), [OpenOrders, DailyTotals])
```

Every command except `nuke` chooses its samizdats the same way, and `get_sds(in_django, samizdats, samizdatmodules)`
in `dbsamizdat.runner` returns that choice, checked and in dependency order. The first source given
wins:

1. an explicit list of classes;
2. the modules named in `samizdatmodules`;
3. in Django, the apps' `dbsamizdat_defs` modules and `DBSAMIZDAT_MODULES`;
4. outside Django, every samizdat class imported so far.

An empty `samizdatmodules`, `[]` or `()`, means no modules were named, the same as `None`.
`refresh` with no modules named keeps only the samizdats already in the database.

## Exceptions

All live in `dbsamizdat.exceptions` and inherit from `SamizdatException`.

| Exception | Raised when |
|---|---|
| `NameClashError` | two classes would create the same database object |
| `DanglingReferenceError` | `deps_on` names something that is not among the samizdats |
| `TypeConfusionError` | an object is both a samizdat and an unmanaged dependency |
| `DependencyCycleError` | the dependencies form a loop |
| `UnsuitableNameError` | a name is too long, not ASCII, or contains `"` |
| `DatabaseError` | a statement failed; the message shows the SQL, the template and what the placeholders became |
| `FunctionSignatureError` | a function could not be signed; the message lists the signatures PostgreSQL has |
