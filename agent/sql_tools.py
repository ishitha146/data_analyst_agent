"""Safe SQL execution for the agent.

Three layers of protection, from cheapest to strongest:

1. Read-only check (check_read_only): parse the SQL with sqlglot and allow
   only a single SELECT query. INSERT, UPDATE, DELETE, DROP, SELECT ... INTO,
   multiple statements and locking reads are refused before touching MySQL.
2. Query plan check (check_query_plan): run EXPLAIN and estimate how many rows
   MySQL would have to read. If the estimate is huge (usually a missing join
   condition or a join on a column without an index), the query is not run
   and the agent is told why, so it can rewrite it.
3. Read-only database user plus a time limit: even if a bad query got past
   the first two checks, the MySQL user can only SELECT, the session is
   read-only, and every query is stopped after a few seconds.
"""

import datetime
import decimal
from dataclasses import dataclass, field

import pymysql
import sqlglot
from sqlglot import exp

from .config import settings

BLOCKED = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter,
           exp.Command, exp.Into, exp.Lock, exp.Merge, exp.TruncateTable)


class SQLError(Exception):
    """Raised with a message the model can read and act on."""


# ---------------------------------------------------------------------------
# 1. Read-only check
# ---------------------------------------------------------------------------
def check_read_only(sql: str) -> None:
    """Raise SQLError unless sql is exactly one read-only SELECT query."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="mysql") if s is not None]
    except sqlglot.errors.ParseError as e:
        raise SQLError(f"SQL could not be parsed: {str(e).splitlines()[0]}") from e
    if len(statements) != 1:
        raise SQLError("Send exactly one SQL statement.")
    tree = statements[0]
    if not isinstance(tree, exp.Query):
        raise SQLError("Only SELECT queries are allowed.")
    for node in tree.walk():
        if isinstance(node, BLOCKED):
            raise SQLError(f"Not allowed in a read-only query: {node.key.upper()}.")


# ---------------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------------
def connect():
    """Connection as the read-only MySQL user, with a per-query time limit."""
    conn = pymysql.connect(host=settings.mysql_host, port=settings.mysql_port,
                           user=settings.mysql_user, password=settings.mysql_password,
                           database=settings.mysql_database, charset="utf8mb4",
                           cursorclass=pymysql.cursors.DictCursor, autocommit=True)
    with conn.cursor() as cur:
        try:  # MySQL 8: milliseconds
            cur.execute(f"SET SESSION MAX_EXECUTION_TIME = {settings.query_timeout_ms}")
        except pymysql.err.MySQLError:  # MariaDB: seconds
            cur.execute(f"SET SESSION max_statement_time = {settings.query_timeout_ms / 1000}")
        cur.execute("SET SESSION TRANSACTION READ ONLY")
    return conn


# ---------------------------------------------------------------------------
# 2. Query plan check
# ---------------------------------------------------------------------------
@dataclass
class PlanCheck:
    estimated_rows: int
    slow: bool
    notes: list[str] = field(default_factory=list)

    def message(self) -> str:
        head = (f"Query plan: about {self.estimated_rows:,} rows would be examined "
                f"(limit {settings.slow_query_rows:,}).")
        return " ".join([head] + self.notes)


def check_query_plan(conn, sql: str) -> PlanCheck:
    """Estimate the work a query needs from MySQL's EXPLAIN output.

    EXPLAIN returns one row per table access. Inside one SELECT, MySQL joins
    tables with nested loops, so the rows it reads multiply: 100k orders
    joined to 100k payments with no usable index is 10 billion row reads.
    We multiply the 'rows' estimates within each SELECT and add the SELECTs.
    """
    with conn.cursor() as cur:
        cur.execute("EXPLAIN " + sql)
        plan = cur.fetchall()

    per_select: dict = {}
    notes = []
    for row in plan:
        rows = int(row.get("rows") or 1)
        per_select[row.get("id")] = per_select.get(row.get("id"), 1) * max(rows, 1)
        if row.get("type") == "ALL" and rows > 50_000 and len(plan) > 1:
            notes.append(f"Full scan of {row.get('table')} (~{rows:,} rows) inside a join; "
                         "join on an indexed key column or add a filter.")
    estimated = int(sum(per_select.values()))
    slow = estimated > settings.slow_query_rows
    if slow and not notes:
        notes.append("Check that every joined table has a join condition.")
    return PlanCheck(estimated_rows=estimated, slow=slow, notes=notes if slow else [])


# ---------------------------------------------------------------------------
# Running a query
# ---------------------------------------------------------------------------
def _plain(value):
    """Convert MySQL values to JSON-friendly Python values."""
    if isinstance(value, decimal.Decimal):
        return float(value)
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat(sep=" ") if isinstance(value, datetime.datetime) else value.isoformat()
    return value


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[list]
    truncated: bool
    plan: PlanCheck


def run_query(sql: str, plan_check: bool = True) -> QueryResult:
    """Validate, plan-check and run one read-only query.

    Raises SQLError with a readable message on any problem, so the agent can
    see what went wrong and correct the query.
    """
    sql = sql.strip().rstrip(";")
    check_read_only(sql)
    conn = connect()
    try:
        plan = check_query_plan(conn, sql) if plan_check else PlanCheck(0, False)
        if plan.slow:
            raise SQLError("Query not run because it looks too slow. " + plan.message())
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchmany(settings.max_rows + 1)
            columns = [d[0] for d in cur.description] if cur.description else []
    except pymysql.err.MySQLError as e:
        raise SQLError(f"MySQL error {e.args[0]}: {e.args[1]}") from e
    finally:
        conn.close()
    truncated = len(rows) > settings.max_rows
    rows = rows[: settings.max_rows]
    return QueryResult(columns=columns,
                       rows=[[_plain(r[c]) for c in columns] for r in rows],
                       truncated=truncated, plan=plan)
