# Template variables

`sql_template` is a Python [`string.Template`](https://docs.python.org/3/library/string.html#template-strings).
These placeholders are filled in; anything else that looks like `$name` is left as it is.

| Class | `${preamble}` | `${postamble}` | `${samizdatname}` |
|---|---|---|---|
| `SamizdatView` | `CREATE VIEW "s"."n" AS` | *(empty)* | `"s"."n"` |
| `SamizdatMaterializedView` | `CREATE MATERIALIZED VIEW "s"."n" AS` | `WITH NO DATA` | `"s"."n"` |
| `SamizdatTable` | `CREATE TABLE "s"."n"` | *(empty)* | `"s"."n"` |
| `SamizdatTable`, `unlogged = True` | `CREATE UNLOGGED TABLE "s"."n"` | *(empty)* | `"s"."n"` |
| `SamizdatFunction` | `CREATE FUNCTION "s"."n"(arguments)` | *not filled in* | `"s"."n"(signature)` |
| `SamizdatTrigger` | `CREATE TRIGGER "n" condition ON "s"."table"` | *not filled in* | `n` (bare) |
| `SamizdatIndex` | `CREATE [UNIQUE] INDEX "n" ON "s"."table" USING method` | *not filled in* | `"s"."n"` |

`s` is the class's `schema` (for an index, its table's schema), `n` its name. For functions, `arguments` is `function_arguments` if
set and `function_arguments_signature` otherwise; `signature` is always
`function_arguments_signature`.

## Rules of thumb

- Keep `${postamble}` in views and tables even though it is empty: then switching to a
  materialized view is a one-word change.
- **`$$` becomes `$`.** Use named dollar quotes (`$BODY$`) in function bodies.
- In an f-string, write the placeholders with doubled braces: `${{preamble}}`.
- To mention another object, interpolate it in Python rather than spelling its name:
  `{OtherView.db_object_identity()}` for views and tables, `{SomeFunction.creation_identity()}`
  to call a function from a trigger.

## Seeing the result

```pycon
>>> print(MyView.create())
>>> MyView.template_substitutions()
{'preamble': 'CREATE VIEW "public"."MyView" AS ', 'postamble': '', 'samizdatname': '"public"."MyView"'}
```

When a `CREATE` fails, the `DatabaseError` shows the template, these substitutions and the
final SQL, and points out common slips such as a `CREATE FUNCTION` written out *and* a
`${preamble}`.
