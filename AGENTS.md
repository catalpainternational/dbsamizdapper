# Working on dbsamizdapper

Notes for anyone (person or agent) changing this repository. User documentation is in `docs/`.

## Commands

| Task | Command |
|---|---|
| Install everything | `just sync` |
| Tests (PostgreSQL 18 in a container) | `just test` · `just test 15 3.14 -k name` |
| Every PostgreSQL and Python | `just test-matrix` |
| Lint, format, types (what CI runs first) | `just ci` · `just fix` |
| Mutation testing | `just mutate` (about half an hour) · `just mutate-summary` |
| Vulnerable dependencies | `just audit` |
| Docs | `just docs` · `just docs-build` |

Use `uv run …` for anything else; never `pip install` into `.venv`.

## Rules

- **Merging.** A pull request here merges once CI is green on its head and a review loop has come
  back clean, without waiting for an approving GitHub review; the maintainer still says yes to
  each merge. Merge with a merge commit, so stacked branches keep their bases and need no rebase.
- **Public API is fixed unless agreed.** Other projects (partisipa-import among them) rely on
  the class names and attributes, the `sql_template` placeholders, `dbsamizdat.api`,
  `dbsamizdat.django_api`, the `dbsamizdat.runner` commands and the CLI. Changing any of them
  needs a decision and a *Breaking* changelog entry.
- **A bug fix starts with a test that fails for the right reason.** Assert exact values, not
  `"x" in output`: the mutation run showed substring checks letting a broken `printdot` pass
  for two years.
- **Tests share one database.** Use the `clean_db` fixture, which gives each test its own copy
  of the connection settings; never change `db_args` in place.
- **Update `CHANGELOG.md`** (*Unreleased*) for anything a user would notice.
- **Type hints on public functions**; `ty check` must pass. Prefer a precise type over an
  ignore; an ignore names its rule (`# ty: ignore[rule]`) and says why.
- **Python 3.13+**: `type` aliases, `match`, `X | Y`; no `typing.Union`, no `exit()`.

## Layout

| Path | What |
|---|---|
| `dbsamizdat/samizdat.py` | the classes users subclass, their SQL generation, and how each kind is found in the database (`catalog_query`, `from_catalog_row`). A new kind of object is one class, listed in `ENTITY_CLASSES` and in `loader.SamizType`, plus a style in `graphvizdot.NODE_STYLES`; tests fail until all three exist |
| `dbsamizdat/samtypes.py` | `FQTuple` (object names), protocols, the `SamizdatMeta` metaclass |
| `dbsamizdat/libgraph.py` | dependency graph: checks, sorting, sidekicks (autorefresh triggers) |
| `dbsamizdat/libdb.py` | reading signed objects back from the database |
| `dbsamizdat/runner/` | commands (`sync`, `refresh`, …), executor, cursor handling, CLI |
| `dbsamizdat/apps.py`, `management/` | Django app, migrate hooks and management command |
| `dbsamizdat/api.py`, `django_api.py` | the Python API |
| `tests/`, `sample_app/` | tests; `sample_app` is a tiny Django app used by them |
| `docs/`, `zensical.toml` | the documentation site |
