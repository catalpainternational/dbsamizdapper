# Troubleshooting

## See the SQL

Every action and its SQL are printed to stderr as they run (`-q` turns that off). To see the SQL
without a database:

```pycon
>>> print(MyView.create())
```

When a statement fails, the `DatabaseError` message shows the SQL, the template, what each
placeholder became and, for common mistakes, a hint.

## Common errors

`syntax error at or near "$"`
:   A placeholder was not filled in. Check the spelling (`${preamble}`, `${postamble}`,
    `${samizdatname}`), that functions and triggers do not use `${postamble}`, and that an
    f-string template doubles its braces.

A function body breaks at `$`
:   `$$` in a template becomes `$`. Use a named dollar quote: `AS $BODY$ … $BODY$`.

`syntax error at or near "CREATE"` in a function
:   The template writes `CREATE FUNCTION name(args)` *and* starts with `${preamble}`, so the
    head appears twice. Keep one; see [Functions](guide/functions-and-triggers.md).

`syntax error at or near "("` in a function
:   The template puts the arguments after `${preamble}`, as in `${preamble}(n integer)`. The
    preamble already ends with them: set `function_arguments_signature` instead.

`FunctionSignatureError`
:   PostgreSQL knows the function under a different signature from
    `function_arguments_signature`. The message lists what PostgreSQL has; copy the right one in.
    With defaults or `OUT` arguments, put the full list in `function_arguments`.

`relation "…" does not exist` while creating
:   The object reads from another samizdat that is not in `deps_on`, so it was created first. Or
    it reads a table that does not exist yet (in Django: one created by a later migration).

`NameClashError`
:   Two classes would create the same object, often the same class name in two modules within
    the same schema. Set `object_name` (or `function_name`) on one, or use another `schema`.

`DanglingReferenceError`
:   Something in `deps_on` is not among the samizdats being synced. Add its module to the
    command, or, if dbsamizdapper does not manage it, move it to `deps_on_unmanaged`.

`DependencyCycleError`
:   The dependencies loop. `dbsamizdat printdot` draws the graph.

`ModuleNotFoundError` for your module
:   The module must be importable from where you run the command: run from the project root,
    set `PYTHONPATH`, or install the project into the environment.

## Things that look wrong but are not

`sync` rebuilds a whole stack after a small change
:   A changed object is dropped with `CASCADE`, which takes everything built on it; those are
    created again from the code. Expensive materialized views at the bottom of a stack make
    this slow.

A table lost its rows
:   Its definition changed, so it was dropped and created again. See
    [Tables](guide/defining-objects.md#tables).

A view changed in the database is not put back
:   Only the signature comment is compared, not the definition. Drop the object (or remove its
    comment) and `sync` recreates it.

BI tools show JSON in object descriptions
:   That is the signature comment.

## Django

Samizdats are not found
:   Check that `dbsamizdat` is in `INSTALLED_APPS`, that the module is called `dbsamizdat_defs`
    and sits in an installed app, or that it is listed in `DBSAMIZDAT_MODULES`.

`migrate` is slow
:   Every migrate that has work to do drops all samizdat objects first and rebuilds them after.
    Try [`DBSAMIZDAT_SMART_MIGRATIONS`](guide/django.md#dbsamizdat_smart_migrations).
