"""REST API for the agent, built with FastAPI.

Endpoints
  GET  /health          is the service up, can it reach MySQL
  GET  /tables          table names and row counts
  POST /ask             {"question": "..."} -> the agent's answer, SQL, rows and step trace
  POST /search_docs     {"query": "..."} -> the documentation chunks RAG would return

Run:  uvicorn api.main:app --reload
Docs: http://localhost:8000/docs (FastAPI builds an interactive page automatically)
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from agent.agent import AgentConfig, DataAnalystAgent
from agent.sql_tools import SQLError, run_query

app = FastAPI(title="Data Analyst Agent",
              description="Ask questions in plain English about the Olist e-commerce database.")

_agent: DataAnalystAgent | None = None


def get_agent() -> DataAnalystAgent:
    """Create the agent once, on first use (building the RAG index takes a moment)."""
    global _agent
    if _agent is None:
        _agent = DataAnalystAgent(config=AgentConfig())
    return _agent


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, examples=["Which state has the most customers?"])


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=2)
    k: int = Field(3, ge=1, le=10)


@app.get("/health")
def health():
    try:
        run_query("SELECT 1 AS ok", plan_check=False)
        db = "ok"
    except SQLError as e:
        db = f"error: {e}"
    return {"status": "ok", "database": db}


@app.get("/tables")
def tables():
    result = run_query(
        "SELECT table_name, table_rows FROM information_schema.tables "
        "WHERE table_schema = DATABASE() ORDER BY table_name", plan_check=False)
    return [{"table": r[0], "approx_rows": r[1]} for r in result.rows]


@app.post("/ask")
def ask(request: AskRequest):
    try:
        return get_agent().ask(request.question).to_dict()
    except Exception as e:  # e.g. the LLM API is down or the key is missing
        raise HTTPException(status_code=502, detail=f"Agent error: {e}") from e


@app.post("/search_docs")
def search_docs(request: SearchRequest):
    return get_agent().docs.search(request.query, k=request.k)
