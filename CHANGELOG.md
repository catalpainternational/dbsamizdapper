# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.2] - 2026-12-16

### Changed
- Every command except `nuke` chooses its samizdats by one rule (see the Python API page). With no
  modules named (`None`, `[]` or `()`), outside Django, `diff`, `printdot` and `get_sds` now use
  every samizdat class imported so far, as `sync` already did. They used to use none, so `diff`
  reported every synced object as extra.
- `refresh` with no modules named now always keeps only the samizdats already in the database,
  as the management command already did. This also applies to `django_api.refresh()` and to
  `cmd_refresh` given `None`. Between a deploy and the next `sync`, a refresh whose code now
  depends on something not yet synced stops with `DanglingReferenceError`, as the management
  command already did; run `sync` first.

### Fixed
- With `DBSAMIZDAT_SMART_MIGRATIONS`, the pre-migrate check compares the database with the apps'
  samizdats, the ones post-migrate syncs. It used to use every samizdat class the program had
  imported, so a class outside the apps could stop the migration or make it drop everything.
- A partitioned `SamizdatTable` (`PARTITION BY ...`) is recognised in the database once created.
  The next `sync` used to fail with "already exists", and `nuke` left the table behind.

## [0.3.1] - 2026-12-16

### Fixed
- `printdot` no longer fails with `KeyError: 'INDEX'` when the samizdats include an index, which
  includes the one `refresh_unique_columns` adds.
- `nuke(samizdatmodules=[...])` in `dbsamizdat.api` and `dbsamizdat.django_api` drops only the
  samizdats defined in or imported into those modules, as documented. It used to drop every signed object in the
  database. As before, `CASCADE` also drops anything that depends on what is dropped.

## [0.3.0] - 2026-12-16

### Added
- `SamizdatIndex` manages an index like any other samizdat. Only indexes dbsamizdat created are
  touched; primary keys and hand-made indexes are left alone.
- `refresh_unique_columns` on a materialized view with `refresh_concurrently` creates the
  unique index that a concurrent refresh needs, and recreates it whenever the view is rebuilt.

### Breaking
- Requires Python 3.13 or later (3.13, 3.14 and 3.15 are tested).
- The `django` extra requires Django 5.2.17 or later; Django 4.2 is out of support and has
  published security advisories against the versions previously allowed.
- Installing the package no longer installs `pytest-cov`, and the `django` extra no longer
  installs `django-stubs`.
- A tuple naming a database object (in `deps_on`, `on_table`, …) must hold strings.
- An error while importing an app's `dbsamizdat_defs`, or a module in `DBSAMIZDAT_MODULES`, now
  stops the command. It used to be logged and skipped, after which `sync` dropped every object
  that module defined.
- A samizdat listed in `deps_on_unmanaged` is now refused with `TypeConfusionError`, as was always
  intended; list it in `deps_on` instead.
- When upgrading, the first `sync` renames the refresh triggers of every materialized view
  after the first one that has `refresh_triggers` (from `t00001_…` to `t00002_…` and so on).
  The views themselves are not rebuilt.
- A new materialized view is filled straight after it is created, not after everything else.
  If it calls a function that reads another samizdat, list that samizdat in the function's
  `deps_on`, or the first refresh fails.
- `dbsamizdat` and `manage.py dbsamizdat` (including `call_command`) now run `sync`, `refresh`
  and `nuke` as one transaction by default, as the Python API and the `migrate` hooks already
  did, so a failure part-way changes nothing. A `refresh` of many views now keeps their locks
  until the last one is done. Pass `--txdiscipline checkpoint` for the old behaviour.
- Importing `dbsamizdat.api` no longer loads a `.env` file. It used to, but only when
  `python-dotenv` happened to be installed, and only a `.env` found above where dbsamizdat
  itself was installed. Call `load_dotenv()` yourself if you keep `DBURL` there. `DBURL` is now
  read each time an API function is called, so setting it after the import works, and
  `dbsamizdat.api.DEFAULT_URL` is gone.

### Fixed
- `dbsamizdat.api.refresh()` (and the runner's `cmd_refresh`) without `samizdatmodules`
  refreshed nothing outside Django; like `sync()`, it now refreshes the samizdats the program
  has imported.
- `refresh --belownodes` failed with a missing-dependency error when a materialized view called
  a function whose arguments were written with type names PostgreSQL spells differently
  (`INT` for `integer`).
- `printdot` drew a disconnected graph with Python class names, and `sync`/`diff` output named
  objects as `<class '…'>`; both use database names again.
- `manage.py dbsamizdat refresh`, `diff` and `printdot` found no objects, so `refresh` did
  nothing and `diff` reported everything as extra.
- `diff` always exited with 100; it now exits 101, 102 or 103 as documented.
- `nuke` with a list of samizdats (used by `DBSAMIZDAT_SMART_MIGRATIONS`) dropped every object.
- Two materialized views refreshed by the same table failed with a name clash, and refresh
  trigger names could change between runs, making `sync` rebuild them needlessly.
- When signing a function failed, the lookup of its real signature used the wrong name and
  never found it; it now signs the one match or lists all candidates.
- A failed sync inside a Django process left the connection in an aborted transaction.
- With `DBSAMIZDAT_SMART_MIGRATIONS = True`, every `migrate` that had migrations to run
  crashed before running them.
- A dependency cycle raised a second error while printing itself instead of naming the objects.
- A sync that failed part-way with the `checkpoint` discipline (until now the default for the
  command line and `manage.py dbsamizdat`) left its new materialized views committed but
  empty, and later syncs never filled them. Each is now committed only once filled. A view
  already left empty this way stays empty until the next `refresh`.
- `manage.py dbsamizdat refresh --belownodes …` failed with "Unknown rootnodes", and apps listed
  in `INSTALLED_APPS` by their `AppConfig` path stopped autodiscovery with an error.
- A function head written out after `${preamble}` now gets a hint in the error message.
- `str()` on `SamizdatModel` and `SamizdatMaterializedModel` themselves raised `AttributeError`.
- Progress output now goes to the current `sys.stderr`, so redirecting it works.
- The definition hash is marked as not for security, so it works on FIPS-mode systems.

### Changed
- Documentation moved to a Zensical site under `docs/`, rewritten, with diagrams.
- Tooling: uv with a committed lock file, ruff with a wider rule set, ty instead of mypy,
  mutmut for mutation testing, `just` recipes that test PostgreSQL 15–19 in containers.
- CI runs one job (Python 3.13, PostgreSQL 18) per ready pull request and per merge.

## [0.2.0] - 2026-02-20

### Added
- Function signature handling documentation (Issue #7)
  - Clear explanation of two approaches for creating functions (Option A: full CREATE FUNCTION, Option B: using `${preamble}`)
  - Complete examples for functions with no parameters, with parameters, and returning tables
  - Common pitfalls section covering signature duplication, empty signature behavior, and missing CREATE FUNCTION errors
  - Comprehensive troubleshooting guide in USAGE.md
- Comprehensive template variable reference (Issue #8)
  - Complete reference of all available template variables (`${preamble}`, `${postamble}`, `${samizdatname}`) by entity type
  - Detailed documentation for function references in triggers using `creation_identity()` method
  - Examples showing template variable usage in functions, triggers, views, tables, and materialized views
  - Template Variable Summary Table for quick reference
- Best Practices and Common Patterns guide (Issue #10)
  - Function Creation Checklist with actionable steps
  - Trigger Creation Checklist with actionable steps
  - Common Patterns section with complete working examples:
    - Simple function (no parameters)
    - Function with parameters
    - Trigger calling function
    - Multi-function dependencies
  - Quick Reference section highlighting common mistakes to avoid
  - Comprehensive test suite (`tests/test_best_practices.py`) verifying all documented patterns
- Enhanced error messages for SQL template processing failures (Issue #9)
  - Error messages now show original template, template variable substitutions, and function signature context
  - Automatic detection of common error patterns with helpful hints:
    - Signature duplication detection
    - Missing CREATE FUNCTION detection
    - Invalid template variable detection
  - Comprehensive troubleshooting documentation in USAGE.md with debugging tips
- Comprehensive integration tests for database operations (30 new tests covering cmd_sync, cmd_refresh, cmd_nuke, cmd_diff, executor, and libdb)
- Unit tests for module import functionality (`tests/test_module_import.py`)
- Unit tests for CLI argument parsing and command execution (`tests/test_cli.py`)
- Unit tests for library API functions (`tests/test_api.py`)
- Unit tests for exception handling (`tests/test_exceptions.py`)
- Unit tests for utility functions (`tests/test_util.py`)
- Unit tests for GraphViz DOT generation (`tests/test_graphvizdot.py`)
- Pre-commit hooks with ruff for automated linting and formatting
- Test coverage reporting with pytest-cov (currently 83.10% coverage)
- Comprehensive usage documentation (`USAGE.md`) with examples for non-Django and Django usage
- Example code demonstrating basic usage patterns (`examples/simple_example.py`)
- Pre-commit installation guide in README with link to uv-based installation
- Module import functionality: CLI and API now properly import modules specified via `samizdatmodules` argument
- `import_samizdat_modules()` function for dynamic module importing

### Changed
- Replaced black, isort, and flake8 with ruff for faster linting and formatting
- Updated GraphViz dot() to use f-strings instead of % formatting for better readability
- Improved error messages and documentation throughout codebase
- Test coverage threshold set to 55% (currently at 83.10%)

### Fixed
- Module discovery bug: CLI now properly imports modules specified via `samizdatmodules` argument instead of relying on manual imports
- Autodiscovery robustness: Added error handling for Django availability and module import failures to prevent silent failures when discovering `dbsamizdat_defs` files
- Sync command autodiscovery: Fixed `cmd_sync` to properly fall back to autodiscovery when no explicit samizdat classes are provided and `samizdatmodules` is empty
- GraphViz dot() now correctly handles TABLE entity types (was missing from styles dictionary)
- GraphViz dot() now handles empty samizdat lists without IndexError when accessing `topsorted[-1]`
- cmd_refresh now filters to only refresh materialized views that exist in the database, preventing errors when code defines matviews that haven't been synced
- Fixed test failures related to SystemExit handling in cmd_diff tests (cmd_diff calls exit())
- Fixed test failures related to class object vs FQTuple comparisons in libdb tests
- Fixed unused variable warnings in test code

## [0.1.0] - 2025-11-19

### Added
- Initial release
- Support for PostgreSQL views, materialized views, functions, and triggers
- Django integration with autodiscovery
- CLI interface for sync, refresh, nuke, diff, and printdot commands
- Library API for programmatic usage
- Dependency graph management
- GraphViz DOT output for visualization
- Transaction discipline options (checkpoint, jumbo, dryrun)

### Changed
- Modernized codebase to use Python 3.12+ features
- Refactored runner.py into focused modules following SOLID principles
- Replaced manual cursor handling with Protocol-based approach

### Fixed
- Various bug fixes from modernization effort

[Unreleased]: https://github.com/catalpainternational/dbsamizdapper/compare/0.3.2...HEAD
[0.3.2]: https://github.com/catalpainternational/dbsamizdapper/compare/0.3.1...0.3.2
[0.3.1]: https://github.com/catalpainternational/dbsamizdapper/compare/0.3.0...0.3.1
[0.3.0]: https://github.com/catalpainternational/dbsamizdapper/compare/0.2.0...0.3.0
[0.2.0]: https://github.com/catalpainternational/dbsamizdapper/compare/0.1.0...0.2.0
[0.1.0]: https://github.com/catalpainternational/dbsamizdapper/releases/tag/0.1.0
