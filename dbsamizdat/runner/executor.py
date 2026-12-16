"""
Command execution engine for runner.

This module contains the core executor that runs database commands
with progress reporting, error handling, and transaction savepoints.
"""

from collections.abc import Iterable
from contextlib import suppress

from ..exceptions import DatabaseError, FunctionSignatureError
from ..loader import SamizType
from ..samizdat import sd_is_function, sd_is_matview
from ..samtypes import Cursor, FQTuple
from ..util import sqlfmt
from .helpers import timer, vprint
from .types import ACTION, ArgType, txstyle


def function_signatures_in_db(cursor: Cursor, schema: str | None, name: str) -> list[str]:
    """The identity arguments of every function called `name` in `schema`, as PostgreSQL writes them"""
    cursor.execute(
        """
        SELECT pg_catalog.pg_get_function_identity_arguments(p.oid)
        FROM pg_catalog.pg_proc p
        JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = %s AND p.proname = %s AND p.prokind NOT IN ('a', 'w', 'p')
        """,
        (schema, name),
    )
    return [row[0] for row in cursor.fetchall()]


def executor(
    yielder: Iterable[tuple[ACTION, SamizType, str]],
    args: ArgType,
    cursor: Cursor,
    max_namelen=0,
    timing=False,
):
    """
    Execute a series of database actions with progress reporting.

    Args:
        yielder: Iterator of (action, samizdat, sql) tuples
        args: ArgType with verbosity and transaction settings
        cursor: Database cursor for execution
        max_namelen: Max name length for formatting (0 = no formatting)
        timing: Whether to show timing information

    Raises:
        DatabaseError: If SQL execution fails
        FunctionSignatureError: If function signature doesn't match

    Features:
        - Progress reporting with optional timing
        - Savepoints for individual action rollback
        - Special handling for function signature errors
        - Transaction checkpointing support

    Example:
        >>> def actions():
        ...     yield "create", MyView, MyView.create()
        ...     yield "sign", MyView, MyView.sign(cursor)
        >>> executor(actions(), args, cursor, timing=True)
    """
    action_timer = timer()
    next(action_timer)

    def progressprint(ix, action_totake, sd: SamizType, sql):
        if args.verbosity:
            if ix:
                # print the processing time of the *previous* action
                vprint(args, f"{next(action_timer):.2f}s" if timing else "")
            vprint(
                args,
                f"%-7s %-17s %-{max_namelen}s ..." % (action_totake, sd.entity_type.value, sd),
                end="",
            )
            vprint(args, f"\n\n{sqlfmt(sql)}\n\n")

    action_cnt = 0
    for ix, progress in enumerate(yielder):
        action_cnt += 1
        progressprint(ix, *progress)
        action_totake, sd, sql = progress
        try:
            try:
                cursor.execute("BEGIN;")  # harmless if already in a tx but raises a warning
                cursor.execute(f"SAVEPOINT action_{action_totake};")
                cursor.execute(sql)
            except Exception as ouch:
                if action_totake != "sign" or not sd_is_function(sd):
                    raise
                # The function exists, but not under the signature we commented on. Look it up
                # by name; if there is exactly one, sign that, else say what we found.
                cursor.execute(f"ROLLBACK TO SAVEPOINT action_{action_totake};")
                candidate_args = function_signatures_in_db(cursor, sd.schema, sd.get_name())
                if len(candidate_args) != 1:
                    raise FunctionSignatureError(sd, candidate_args) from ouch
                found = FQTuple(schema=sd.schema, object_name=sd.get_name(), args=candidate_args[0])
                comment_sql = cursor.mogrify(
                    f"COMMENT ON {sd.entity_type.value} {found.db_object_identity()} IS %s;", (sd.dbinfo(),)
                )
                try:
                    cursor.execute(comment_sql.decode() if isinstance(comment_sql, bytes) else comment_sql)
                except Exception:
                    cursor.execute(f"ROLLBACK TO SAVEPOINT action_{action_totake};")
                    raise FunctionSignatureError(sd, candidate_args) from ouch
        except FunctionSignatureError:
            raise  # already explains itself, with the candidate signatures
        except Exception as dberr:
            # Capture template context for better error messages
            template = None
            substitutions = None

            if action_totake == "create":
                with suppress(Exception):  # the error message does without them, if need be
                    template = sd.get_sql_template()
                    substitutions = sd.template_substitutions()

            raise DatabaseError(f"{action_totake} failed", dberr, sd, sql, template, substitutions)
        cursor.execute(f"RELEASE SAVEPOINT action_{action_totake};")
        # With checkpoint, commit only finished objects: not between creating and signing (an
        # unsigned object is one we would not recognise as ours), nor between signing a new
        # materialized view and its first refresh (it would stay empty)
        unfinished = action_totake == "create" or (action_totake == "sign" and sd_is_matview(sd))
        if args.txdiscipline == txstyle.CHECKPOINT.value and not unfinished:
            cursor.execute("COMMIT;")

    if action_cnt:
        vprint(args, f"{next(action_timer):.2f}s" if timing else "")
