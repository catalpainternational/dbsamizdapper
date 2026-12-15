"""A module holding one materialized view, for tests that load samizdats by module name"""

from dbsamizdat import SamizdatMaterializedView


class MatViewInModule(SamizdatMaterializedView):
    sql_template = "${preamble} SELECT 1 AS one ${postamble}"
