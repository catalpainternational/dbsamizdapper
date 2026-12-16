# Classes

All classes are importable from `dbsamizdat`. Subclass one per database object; the classes are
used as they are and never instantiated.

```mermaid
classDiagram
    direction LR
    Samizdat <|-- SamizdatView
    Samizdat <|-- SamizdatTable
    Samizdat <|-- SamizdatFunction
    Samizdat <|-- SamizdatTrigger
    Samizdat <|-- SamizdatIndex
    Samizdat <|-- SamizdatMaterializedView
    Samizdat <|-- SamizdatQuerySet
    SamizdatQuerySet <|-- SamizdatModel
    SamizdatQuerySet <|-- SamizdatMaterializedQuerySet
    SamizdatMaterializedView <|-- SamizdatMaterializedQuerySet
    SamizdatModel <|-- SamizdatMaterializedModel
    SamizdatMaterializedView <|-- SamizdatMaterializedModel
    class Samizdat {
        sql_template
        schema = "public"
        object_name
        deps_on = set()
        deps_on_unmanaged = set()
        create() / drop() / sign()
        fq() / db_object_identity()
        definition_hash()
    }
    class SamizdatTable {
        unlogged = False
    }
    class SamizdatMaterializedView {
        refresh_concurrently = False
        refresh_triggers = set()
        refresh_unique_columns = ()
        refresh()
    }
    class SamizdatFunction {
        function_arguments_signature = ""
        function_arguments
        function_name
        creation_identity()
    }
    class SamizdatTrigger {
        on_table
        condition
    }
    class SamizdatIndex {
        on_table
        unique = False
        method = "btree"
    }
    class SamizdatQuerySet {
        queryset
    }
    class SamizdatModel {
        model
    }
```

## Attributes

| Attribute | On | Default | Meaning |
|---|---|---|---|
| `sql_template` | all but queryset classes | *required* | The SQL, with [placeholders](template-variables.md). A string, or a classmethod returning one. |
| `schema` | all | `"public"` | Schema to create the object in (triggers use their table's). |
| `object_name` | all but functions and models | class name | Name in the database. |
| `deps_on` | all | `set()` | Samizdats this one reads from. See [Dependencies](../guide/defining-objects.md#dependencies). |
| `deps_on_unmanaged` | all | `set()` | Other database objects this one reads from. |
| `unlogged` | `SamizdatTable` | `False` | Create an `UNLOGGED` table. |
| `refresh_concurrently` | materialized views | `False` | Refresh with `CONCURRENTLY`. |
| `refresh_triggers` | materialized views | `set()` | Tables whose changes refresh the view. |
| `refresh_unique_columns` | materialized views | `()` | With `refresh_concurrently`, the columns of the unique index it needs; created for you. |
| `function_arguments_signature` | `SamizdatFunction` | `""` | The identifying argument types. |
| `function_arguments` | `SamizdatFunction` | the signature | Full argument list, if different. |
| `function_name` | `SamizdatFunction` | class name | Name in the database. |
| `on_table` | `SamizdatTrigger` | *required* | The table the trigger is on. |
| `condition` | `SamizdatTrigger` | *required* | `BEFORE INSERT`, `AFTER UPDATE OR DELETE`, … |
| `on_table` | `SamizdatIndex` | *required* | The table or materialized view the index is on. |
| `unique` | `SamizdatIndex` | `False` | Create a `UNIQUE` index. |
| `method` | `SamizdatIndex` | `"btree"` | Index method: `btree`, `gin`, `gist`, `brin`, `hash`. |
| `queryset` | queryset and model classes | *required* | The Django queryset to select from. |
| `model` | model classes | *required* | Unmanaged Django model; the view takes its `db_table` as name. |

## Methods

All are classmethods.

| Method | Returns |
|---|---|
| `create()` | the `CREATE` SQL, placeholders filled in |
| `drop(if_exists=False)` | `DROP … CASCADE` |
| `sign(cursor)` | the `COMMENT ON …` that marks the object as managed |
| `template_substitutions()` | what each placeholder stands for |
| `fq()` | the `FQTuple(schema, object_name, args)` naming the object |
| `db_object_identity()` | the quoted name: `"schema"."name"`, or `"schema"."name"(signature)` for functions |
| `creation_identity()` | functions: `"schema"."name"(arguments)`, as used in `CREATE FUNCTION` and `EXECUTE FUNCTION` |
| `definition_hash()` | the fingerprint stored in the signature |
| `refresh(concurrent_allowed=True)` | materialized views: the `REFRESH MATERIALIZED VIEW` SQL |

`str(SomeClass)` gives the short name used in output and graphs: `OpenOrders`, or
`reports.DailyTotals` outside `public`, or `greet(name text)` for a function.
