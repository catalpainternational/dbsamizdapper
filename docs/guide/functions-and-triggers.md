# Functions and triggers

## Functions

A PostgreSQL function is identified by its schema, its name *and* its argument types:
`"public"."greet"(text)` and `"public"."greet"(text, integer)` are two different functions.
`SamizdatFunction` therefore needs the arguments as well as the body.

```python
from dbsamizdat import SamizdatFunction


class Greet(SamizdatFunction):
    function_arguments_signature = "name text"
    sql_template = """
        ${preamble}
        RETURNS text AS $BODY$
            SELECT format('Hello, %s!', name)
        $BODY$ LANGUAGE sql IMMUTABLE;
    """
```

`${preamble}` becomes `CREATE FUNCTION "public"."Greet"(name text)`; the template carries on from
`RETURNS`. With no arguments, leave `function_arguments_signature` at its default `""` and the
preamble ends in `()`.

| Attribute | Default | Meaning |
|---|---|---|
| `function_arguments_signature` | `""` | The arguments that identify the function, without parentheses: `"name text, n integer"`. |
| `function_arguments` | the signature | The full argument list used in `CREATE FUNCTION`, when it differs from the signature (defaults, `OUT`, `INOUT`, `VARIADIC`). |
| `function_name` | the class name | The name in the database. Lets several classes define overloads of one function. |

### Defaults and `OUT` arguments

PostgreSQL identifies a function by its input argument types only. When the full argument list
has defaults or `OUT` arguments, give both:

```python
class Page(SamizdatFunction):
    function_arguments = "size integer DEFAULT 50, OUT first integer, OUT last integer"
    function_arguments_signature = "size integer"
    sql_template = """
        ${preamble}
        AS $BODY$ SELECT 1, size $BODY$ LANGUAGE sql;
    """
```

### Overloads

Two classes cannot share a Python name in one module, so use `function_name`:

```python
class GreetByName(SamizdatFunction):
    function_name = "greet"
    function_arguments_signature = "name text"
    sql_template = "${preamble} RETURNS text AS $BODY$ SELECT 'Hi ' || name $BODY$ LANGUAGE sql;"


class GreetTwice(SamizdatFunction):
    function_name = "greet"
    function_arguments_signature = "name text, times integer"
    sql_template = "${preamble} RETURNS text AS $BODY$ SELECT repeat('Hi ' || name, times) $BODY$ LANGUAGE sql;"
```

To depend on one overload by tuple, include the signature: `("public", "greet", "name text")`.

### Writing the whole `CREATE FUNCTION` yourself

You can leave `${preamble}` out and write the head in full. Then keep
`function_arguments_signature` in step with it, because dbsamizdapper uses the signature to sign
the function afterwards:

```python
class Double(SamizdatFunction):
    function_arguments_signature = "n integer"
    sql_template = """
        CREATE FUNCTION "public"."Double"(n integer)
        RETURNS integer AS $BODY$ SELECT n * 2 $BODY$ LANGUAGE sql;
    """
```

Do **not** write `CREATE FUNCTION` *and* use `${preamble}`; the head then appears twice.

### When the signature does not match

If PostgreSQL's signature for the new function differs from `function_arguments_signature`
(say the template declares arguments the attribute leaves out), signing fails. dbsamizdapper then
looks the function up by schema and name:

- exactly one function of that name: it signs that one and carries on;
- several, or none: it stops with a `FunctionSignatureError` that lists the signatures it found,
  so you can copy the right one into `function_arguments_signature`.

## Triggers

A trigger belongs to a table, so `SamizdatTrigger` needs the table and the firing condition.
The template carries on from where `CREATE TRIGGER … ON table` leaves off:

```python
from dbsamizdat import SamizdatFunction, SamizdatTrigger


class TouchUpdatedAt(SamizdatFunction):
    sql_template = """
        ${preamble}
        RETURNS trigger AS $BODY$
        BEGIN
            NEW.updated_at := now();
            RETURN NEW;
        END;
        $BODY$ LANGUAGE plpgsql;
    """


class OrdersTouch(SamizdatTrigger):
    on_table = "orders"
    condition = "BEFORE UPDATE"
    deps_on = {TouchUpdatedAt}
    sql_template = f"""
        ${{preamble}}
        FOR EACH ROW EXECUTE FUNCTION {TouchUpdatedAt.creation_identity()};
    """
```

| Attribute | Required | Meaning |
|---|---|---|
| `on_table` | yes | The table: a name, a `(schema, name)` tuple, a samizdat class (such as a `SamizdatTable`) or a Django model. |
| `condition` | yes | `{BEFORE \| AFTER \| INSTEAD OF} {event [OR …]}`, for example `"AFTER INSERT OR UPDATE"`. |

Some things to know about triggers:

- The trigger is named after the class, unquoted in `${samizdatname}` and quoted in the
  preamble. It lives in its table's schema; `schema` on the class is not used.
- Inside the graph a trigger is called `<name>__on__<table>`, since PostgreSQL only requires
  trigger names to be unique per table.
- The table is added to `deps_on_unmanaged` automatically.
- Template variables only describe the object being created. To call a function, interpolate
  its `creation_identity()` as above, and list it in `deps_on` so it is created first.
