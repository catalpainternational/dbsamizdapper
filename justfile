# Development tasks for dbsamizdapper. Run `just` to list them.
#
# Tests need a PostgreSQL server. `just test` starts one in a container (podman, or docker
# if podman is missing), runs the suite against it and removes it afterwards. Each
# PostgreSQL major version gets its own container and port (5400 + version, so 18 -> 5418),
# so several versions can run side by side.

set positional-arguments := false

# PostgreSQL major versions we support (oldest first). Keep in step with CI.
pg_versions := "15 16 17 18 19"
# Python versions we support (oldest first). Keep in step with CI and pyproject.toml.
py_versions := "3.13 3.14 3.15"
default_pg := "18"
default_py := "3.13"
engine := `command -v podman >/dev/null 2>&1 && echo podman || echo docker`

default:
    @just --list

# Install every dependency group and extra into .venv
sync py=default_py:
    uv sync --python {{ py }} --all-groups --all-extras

# Start PostgreSQL <pg> in a container, waiting until it accepts connections
db-up pg=default_pg:
    #!/usr/bin/env bash
    set -euo pipefail
    name="dbsamizdapper-pg{{ pg }}"
    port=$((5400 + {{ pg }}))
    if [ -z "$({{ engine }} ps -q --filter name="^${name}$")" ]; then
        {{ engine }} rm -f "$name" >/dev/null 2>&1 || true
        {{ engine }} run -d --rm --name "$name" -p "127.0.0.1:${port}:5432" \
            -e POSTGRES_HOST_AUTH_METHOD=trust \
            "docker.io/library/postgres:{{ pg }}-alpine" >/dev/null
    fi
    for _ in $(seq 60); do
        if {{ engine }} exec "$name" pg_isready -U postgres -h 127.0.0.1 -q 2>/dev/null; then
            echo "PostgreSQL {{ pg }} is ready on port ${port}"
            exit 0
        fi
        sleep 0.5
    done
    echo "PostgreSQL {{ pg }} did not become ready" >&2
    exit 1

# Stop and remove the PostgreSQL <pg> container
db-down pg=default_pg:
    @-{{ engine }} stop "dbsamizdapper-pg{{ pg }}" >/dev/null 2>&1

# Run the tests against PostgreSQL <pg> on Python <py> (extra args go to pytest)
test pg=default_pg py=default_py *args:
    #!/usr/bin/env bash
    set -euo pipefail
    just db-up {{ pg }}
    trap 'just db-down {{ pg }}' EXIT
    # Other Pythons get their own environment, so .venv stays on the default one
    if [ "{{ py }}" != "{{ default_py }}" ]; then export UV_PROJECT_ENVIRONMENT=".venvs/py{{ py }}"; fi
    DB_PORT=$((5400 + {{ pg }})) uv run --python {{ py }} --all-groups --all-extras pytest {{ args }}

# Run the tests against an already running PostgreSQL <pg> (see db-up)
test-only pg=default_pg *args:
    DB_PORT=$((5400 + {{ pg }})) uv run --all-groups --all-extras pytest {{ args }}

# Run only the tests that need no database
test-unit *args:
    uv run --all-groups --all-extras pytest -m unit {{ args }}

# Every supported PostgreSQL on the oldest Python, then every Python on the newest PostgreSQL
test-matrix:
    #!/usr/bin/env bash
    set -euo pipefail
    newest_pg="$(echo {{ pg_versions }} | awk '{print $NF}')"
    for pg in {{ pg_versions }}; do
        echo "=== PostgreSQL $pg, Python {{ default_py }}"
        just test "$pg" {{ default_py }} -q --no-cov -p no:cacheprovider
    done
    for py in {{ py_versions }}; do
        echo "=== PostgreSQL $newest_pg, Python $py"
        just test "$newest_pg" "$py" -q --no-cov -p no:cacheprovider
    done

# One mutant at a time, as the tests share one database. Results stay in mutants/;
# `uv run mutmut browse` explores them, `uv run mutmut show <name>` shows one.
# Mutation testing: change the code in small ways and check that a test fails each time
mutate pg=default_pg *args:
    #!/usr/bin/env bash
    set -euo pipefail
    just db-up {{ pg }}
    trap 'just db-down {{ pg }}' EXIT
    DB_PORT=$((5400 + {{ pg }})) uv run --all-groups --all-extras mutmut run --max-children 1 {{ args }}
    uv run python scripts/mutation_summary.py

# Per-module table of the last mutation run
mutate-summary:
    uv run python scripts/mutation_summary.py

# Lint with ruff
lint:
    uv run ruff check .

# Check formatting with ruff
format-check:
    uv run ruff format --check .

# Format and apply safe lint fixes
fix:
    uv run ruff check --fix .
    uv run ruff format .

# Type check with ty
typecheck:
    uv run ty check

# Look for known vulnerabilities in the locked dependencies
audit:
    #!/usr/bin/env bash
    set -euo pipefail
    req="$(mktemp)"
    trap 'rm -f "$req"' EXIT
    uv export --quiet --format requirements-txt --all-groups --all-extras --no-emit-project -o "$req"
    uvx pip-audit --strict --disable-pip -r "$req"

# The checks CI runs before the tests
ci: lint format-check typecheck

# Serve the documentation with live reload on http://localhost:8000
docs:
    uv run --group docs zensical serve

# Build the documentation into site/
docs-build:
    uv run --group docs zensical build --clean

# Tag the version in pyproject.toml on main and push it; .github/workflows/publish.yml publishes it
release:
    #!/usr/bin/env bash
    set -euo pipefail
    git fetch --quiet origin main
    [ -z "$(git status --porcelain)" ] || { echo "Commit or stash your changes first." >&2; exit 1; }
    [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] || { echo "Check out an up-to-date main first." >&2; exit 1; }
    version="$(uv run --no-project python -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')"
    [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "The Publish workflow only takes X.Y.Z versions, not $version." >&2; exit 1; }
    echo "Tagging $version and pushing it; the Publish workflow takes it to PyPI."
    git tag "$version"
    git push origin "refs/tags/$version"

# Remove caches and reports
clean:
    rm -rf site mutants .pytest_cache htmlcov .coverage coverage.xml .ruff_cache .venvs
    find . -type d -name __pycache__ -prune -exec rm -r {} +
