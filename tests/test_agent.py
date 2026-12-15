"""Unit tests. They need the MySQL database loaded (python db/load_data.py)
but no LLM key: the agent loop is tested with a scripted model.

Run:  pytest
"""

import pytest
from fastapi.testclient import TestClient

from agent.agent import AgentConfig, DataAnalystAgent
from agent.llm import ScriptedLLM, tool_call
from agent.rag import tfidf_store
from agent.sql_tools import SQLError, check_read_only, run_query
from eval.scoring import is_correct, values_match

try:
    run_query("SELECT 1", plan_check=False)
    HAVE_DB = True
except Exception:
    HAVE_DB = False
needs_db = pytest.mark.skipif(not HAVE_DB, reason="MySQL olist database not available")


# ---------------- read-only check (no database needed) ----------------
@pytest.mark.parametrize("sql", [
    "SELECT * FROM orders",
    "WITH x AS (SELECT 1 AS a) SELECT a FROM x",
    "SELECT 1 UNION SELECT 2",
])
def test_allows_select(sql):
    check_read_only(sql)


@pytest.mark.parametrize("sql", [
    "DELETE FROM orders",
    "UPDATE orders SET order_status = 'x'",
    "DROP TABLE orders",
    "INSERT INTO sellers VALUES ('a', '1', 'b', 'SP')",
    "SELECT 1; DROP TABLE orders",
    "SELECT * FROM orders FOR UPDATE",
    "SELECT * INTO OUTFILE '/tmp/x' FROM orders",
])
def test_blocks_writes(sql):
    with pytest.raises(SQLError):
        check_read_only(sql)


# ---------------- RAG (no database needed) ----------------
def test_rag_finds_the_right_business_rule():
    store = tfidf_store()
    top = [r["id"] for r in store.search("How many repeat customers are there?")]
    assert top[0] == "rule:repeat_customers"


# ---------------- query plan check ----------------
@needs_db
def test_plan_check_blocks_a_join_without_condition():
    with pytest.raises(SQLError, match="too slow"):
        run_query("SELECT COUNT(*) FROM order_items i, order_payments p")


@needs_db
def test_good_query_runs():
    result = run_query("SELECT COUNT(*) AS n FROM orders")
    assert result.rows == [[99441]]


# ---------------- agent loop with a scripted model ----------------
@needs_db
def test_agent_corrects_a_failed_query():
    llm = ScriptedLLM([
        tool_call("search_docs", query="number of orders"),
        tool_call("run_sql", query="SELECT COUNT(*) FROM order"),        # wrong table name
        tool_call("run_sql", query="SELECT COUNT(*) AS n FROM orders"),  # fixed
        tool_call("final_answer", answer="There are 99,441 orders.",
                  sql="SELECT COUNT(*) AS n FROM orders"),
    ])
    agent = DataAnalystAgent(llm=llm, docs=tfidf_store(), config=AgentConfig())
    result = agent.ask("How many orders are there?")
    assert result.status == "answer"
    assert result.sql_errors == 1
    assert result.rows == [[99441]]
    assert [s["action"] for s in result.steps] == ["search_docs", "run_sql", "run_sql", "final_answer"]


@needs_db
def test_without_self_correction_the_first_error_ends_the_run():
    llm = ScriptedLLM([tool_call("run_sql", query="SELECT COUNT(*) FROM order")])
    agent = DataAnalystAgent(llm=llm, config=AgentConfig(use_rag=False, self_correct=False))
    assert agent.ask("How many orders are there?").status == "failed"


def test_agent_can_ask_for_clarification():
    llm = ScriptedLLM([tool_call("ask_clarification", question="Which month do you mean?")])
    agent = DataAnalystAgent(llm=llm, config=AgentConfig(use_rag=False))
    result = agent.ask("What were sales last month?")
    assert (result.status, result.answer) == ("clarification", "Which month do you mean?")


# ---------------- scoring ----------------
def test_scoring_accepts_rounding_and_percent_forms():
    assert values_match(8.11, 8.1093)
    assert values_match(8.11, 0.0811)
    assert not values_match(8.11, 9.2)


def test_scoring_checks_clarification_questions():
    item = {"expect": "clarification"}
    assert is_correct(item, {"status": "clarification"}, None)
    assert not is_correct(item, {"status": "answer", "rows": [], "answer": "42"}, None)


# ---------------- API ----------------
@needs_db
def test_api_health_and_ask():
    import api.main as api_main
    api_main._agent = DataAnalystAgent(
        llm=ScriptedLLM([tool_call("run_sql", query="SELECT COUNT(*) AS n FROM sellers"),
                         tool_call("final_answer", answer="3,095 sellers.",
                                   sql="SELECT COUNT(*) AS n FROM sellers")]),
        config=AgentConfig(use_rag=False))
    client = TestClient(api_main.app)
    assert client.get("/health").json()["database"] == "ok"
    body = client.post("/ask", json={"question": "How many sellers?"}).json()
    assert body["status"] == "answer" and body["rows"] == [[3095]]
    assert client.post("/ask", json={"question": "x"}).status_code == 422
