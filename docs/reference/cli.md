# Command line

```text
dbsamizdat [--quiet | --verbose] COMMAND ...
```

The same commands are available as `python -m dbsamizdat.runner` and, in Django projects, as
`./manage.py dbsamizdat` (see [Django](../guide/django.md#the-management-command)).

`MODULES` are importable module names, such as `myapp.views`; each is imported and searched for
samizdat classes. `DBURL` is a [libpq connection string](https://www.postgresql.org/docs/current/libpq-connect.html#LIBPQ-CONNSTRING).

| Command | Arguments | Does |
|---|---|---|
| `sync` | `DBURL MODULES… [-t T]` | Make the database match the code: drop what is gone or changed, create what is new, refresh new materialized views. |
| `refresh` | `DBURL MODULES… [-t T] [-b NAME…]` | Refresh materialized views in dependency order, optionally only those below `NAME`s. |
| `diff` | `DBURL MODULES…` | List objects only in the database and only in the code, and exit with a code that says which. |
| `nuke` | `DBURL [-t T]` | Drop every object in the database that carries a dbsamizdat signature, whatever module it came from. |
| `printdot` | `MODULES…` | Print the dependency graph in GraphViz `dot` format. Needs no database. |

## Options

`--quiet`, `-q`
:   Print nothing but errors. Goes before the command: `dbsamizdat -q sync …`.

`--verbose`, `-v`
:   Accepted, but currently prints nothing extra: by default each action is already printed to
    stderr as it runs.

`--txdiscipline`, `-t` `{checkpoint,jumbo,dryrun}`
:   How to commit. `jumbo` (the default) commits once at the end; `checkpoint` commits after each
    finished object; `dryrun` rolls everything back. See [Transactions](../how-it-works.md#transactions).

`--belownodes`, `-b` `NAME…`
:   For `refresh`: only views that depend, directly or indirectly, on these objects. Names are
    bare names in `public` (`orders`) as given on the command line.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success; for `diff`, no differences. |
| 1 | A dbsamizdat error (printed after `FATAL:`), such as a dependency cycle or a failed statement. |
| 101 | `diff`: there are signed objects in the database that the code does not define. |
| 102 | `diff`: the code defines objects the database does not have. |
| 103 | `diff`: both. |

`diff` therefore works as a check in CI or before a deploy:

```console
$ dbsamizdat diff "$DATABASE_URL" myapp.views || echo "run dbsamizdat sync"
```

## Graphs

```console
$ dbsamizdat printdot myapp.views | dot -Tsvg > graph.svg
$ dbsamizdat printdot myapp.views | xdot -
```

![A printdot graph](../assets/example_graphviz.png)

| Shape | Object |
|---|---|
| Yellow house | a table or other unmanaged object |
| Grey box | view |
| Light blue box | table |
| Red 3-D box | materialized view |
| Green hexagon | function |
| Purple arrow box | trigger |

Black edges are `deps_on`, red edges start at an unmanaged object, and a dashed blue edge with a
ball head marks a table whose changes refresh a materialized view (the generated trigger and
function are left out).
