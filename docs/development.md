# Development

## Set up

You need [uv](https://docs.astral.sh/uv/), [just](https://just.systems/) and podman (or docker)
for the test databases.

```console
$ git clone https://github.com/catalpainternational/dbsamizdapper
$ cd dbsamizdapper
$ just sync          # .venv with every group and extra, Python 3.13
$ just               # list the recipes
```

## Tests

The tests need PostgreSQL. `just test` starts one in a throwaway container, runs the tests and
removes it:

```console
$ just test                 # PostgreSQL 18, Python 3.13
$ just test 15 3.14 -k sync # PostgreSQL 15, Python 3.14, extra pytest arguments
$ just test-matrix          # every supported PostgreSQL, then every supported Python
$ just test-unit            # only the tests that need no database
```

Each PostgreSQL version gets its own container and port (5400 + version, so 18 listens on 5418),
so several can run at once. To keep one running while you work:

```console
$ just db-up 18
$ just test-only 18 tests/test_sample.py
$ just db-down 18
```

Without `just`, point the tests at any PostgreSQL you can create objects in with `DB_PORT`
(localhost) or `DB_URL`. A `.env` file is read; see `.env.example`.

```mermaid
flowchart LR
    just["just test 17 3.14"] --> up["db-up 17<br/>postgres:17-alpine on :5417"]
    up --> run["uv run --python 3.14<br/>pytest (DB_PORT=5417)"]
    run --> down["db-down 17"]
```

Other Pythons get their own environments under `.venvs/`, so `.venv` stays on 3.13.

## Mutation testing

Coverage says which lines ran; mutation testing says whether the tests would notice if those lines
were wrong. [mutmut](https://mutmut.readthedocs.io/) makes many small changes ("mutants") to the
code, such as flipping a comparison or dropping a call, and runs the tests that reach each one.
A mutant the tests do not catch marks a weak spot.

```console
$ just mutate            # about half an hour; results stay in mutants/
$ just mutate-summary    # per-module table of the last run
$ uv run mutmut browse   # look through the survivors
$ uv run mutmut show dbsamizdat.libgraph.x_depsort__mutmut_3
```

Mutants run one at a time because the tests share one database; in parallel they interfere and
report mutants as caught when they are not.

Not every survivor needs a test. Changes to help text, log wording or argparse metavars are
usually harmless. A survivor in `libgraph`, `libdb`, the runner or the SQL generation usually
means a missing assertion.

## Code quality

```console
$ just ci        # ruff check, ruff format --check, ty check: what CI runs first
$ just fix       # ruff's safe fixes and formatting
$ just audit     # known vulnerabilities in the locked dependencies
```

Settings for ruff, ty, pytest, coverage and mutmut are all in `pyproject.toml`. The optional
pre-commit hooks run the same checks:

```console
$ uv tool install pre-commit --with pre-commit-uv
$ pre-commit install
```

## Documentation

```console
$ just docs        # serve on http://localhost:8000 with live reload
$ just docs-build  # build into site/
```

The site is built with [Zensical](https://zensical.org/) from `docs/`; the navigation is in
`zensical.toml`. Diagrams are [Mermaid](https://mermaid.js.org/) code blocks.

## Dependencies

`uv.lock` pins everything for development and CI. To update:

```console
$ uv lock --upgrade
$ just audit && just test-matrix
```

## Continuous integration

CI runs once per pull request that is ready for review (drafts are skipped) and on each merge to
`main`: one job on Python 3.13 and PostgreSQL 18 with lint, format, type checks and the tests.
The other versions are covered by `just test-matrix` before release.

## Releasing

1. Update `version` in `pyproject.toml` and move the *Unreleased* notes in `CHANGELOG.md`
   under the new version.
2. `just test-matrix`, `just ci` and `just audit` pass.
3. Merge that change, then run `just release` on an up-to-date `main`. It tags `X.Y.Z` (no
   `v`) and pushes the tag, and the *Publish* workflow builds and uploads it to PyPI with
   trusted publishing. The workflow refuses a tag that is not on `main` or does not match the
   version in `pyproject.toml`.
4. Add a GitHub release for the tag, with the version's changelog section as its notes.
