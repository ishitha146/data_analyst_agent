"""The agent loop.

An agent is a language model in a loop with tools:

    question -> model decides next action -> our code runs that tool
             -> result goes back to the model -> model decides again ...
             -> until the model calls final_answer or ask_clarification

At every step the model chooses between:
    search_docs        read documentation (RAG)
    run_sql            query the database (read-only, plan-checked)
    ask_clarification  stop and ask the user, when the question is ambiguous
    final_answer       stop and answer

Three switches in AgentConfig let us measure what each idea adds
(see eval/run_eval.py):
    use_rag       give the model the search_docs tool
    self_correct  when SQL fails, show the error and let the model retry;
                  if off, the first SQL error ends the run
    plan_check    run EXPLAIN before each query and refuse very slow ones
"""

import json
import time
from dataclasses import asdict, dataclass, field

from .config import settings
from .llm import LLMClient
from .prompts import system_prompt, tool_definitions
from .sql_tools import SQLError, run_query

ROWS_SHOWN_TO_MODEL = 20


@dataclass
class AgentConfig:
    use_rag: bool = True
    self_correct: bool = True
    plan_check: bool = True
    max_steps: int = settings.max_steps
    max_sql_errors: int = settings.max_sql_retries


@dataclass
class AgentResult:
    status: str                      # answer | clarification | failed
    answer: str = ""
    sql: str = ""
    columns: list = field(default_factory=list)
    rows: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    sql_errors: int = 0
    seconds: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


class DataAnalystAgent:
    def __init__(self, llm=None, docs=None, config: AgentConfig | None = None):
        self.config = config or AgentConfig()
        self.llm = llm or LLMClient()
        self.docs = docs
        if self.config.use_rag and self.docs is None:
            from .rag import DocStore
            self.docs = DocStore()
        self.tools = tool_definitions(self.config.use_rag)

    # ------------------------------------------------------------------
    def ask(self, question: str) -> AgentResult:
        start = time.time()
        messages = [
            {"role": "system", "content": system_prompt(self.config.use_rag, self.config.self_correct)},
            {"role": "user", "content": question},
        ]
        result = AgentResult(status="failed")
        last_ok = None  # (sql, QueryResult) of the last query that ran

        for step in range(1, self.config.max_steps + 1):
            reply = self.llm.chat(messages, self.tools)
            messages.append(reply)
            calls = reply.get("tool_calls") or []

            if not calls:  # the model answered in plain text without a tool
                result.status, result.answer = "answer", (reply.get("content") or "").strip()
                result.steps.append({"step": step, "action": "text", "detail": result.answer[:300]})
                break

            finished = False
            for call in calls:
                name = call["function"]["name"]
                try:
                    args = json.loads(call["function"].get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {}
                output, record = self._run_tool(name, args, result)
                record["step"] = step
                result.steps.append(record)
                messages.append({"role": "tool", "tool_call_id": call.get("id", name), "content": output})

                if name == "run_sql" and record.get("ok"):
                    last_ok = (args.get("query", ""), record.pop("_result"))
                if name in ("final_answer", "ask_clarification"):
                    finished = True
                    break
                if name == "run_sql" and not record.get("ok"):
                    if not self.config.self_correct or result.sql_errors > self.config.max_sql_errors:
                        result.status, result.answer = "failed", f"SQL failed: {output}"
                        finished = True
                        break
            if finished:
                break
        else:
            result.answer = result.answer or f"Stopped after {self.config.max_steps} steps without an answer."

        # Attach the data behind the answer: the last query that actually ran
        # and its rows. The model sometimes rewrites the SQL in final_answer
        # (new aliases, tidied spacing); reporting the query that really ran
        # keeps the answer, SQL and rows consistent.
        if result.status == "answer" and last_ok:
            result.sql = last_ok[0]
            result.columns, result.rows = last_ok[1].columns, last_ok[1].rows
        result.seconds = round(time.time() - start, 2)
        return result

    # ------------------------------------------------------------------
    def _run_tool(self, name: str, args: dict, result: AgentResult) -> tuple[str, dict]:
        """Run one tool. Returns (text for the model, record for the trace)."""
        if name == "search_docs" and self.docs is not None:
            hits = self.docs.search(args.get("query", ""), k=3)
            text = "\n\n---\n\n".join(h["text"] for h in hits)
            return text, {"action": "search_docs", "input": args.get("query", ""),
                          "detail": [h["id"] for h in hits]}

        if name == "run_sql":
            sql = args.get("query", "")
            try:
                qr = run_query(sql, plan_check=self.config.plan_check)
            except SQLError as e:
                result.sql_errors += 1
                return f"ERROR: {e}", {"action": "run_sql", "input": sql, "ok": False, "detail": str(e)}
            shown = qr.rows[:ROWS_SHOWN_TO_MODEL]
            text = json.dumps({"columns": qr.columns, "rows": shown, "row_count": len(qr.rows),
                               "truncated": qr.truncated or len(qr.rows) > len(shown)}, default=str)
            return text, {"action": "run_sql", "input": sql, "ok": True,
                          "detail": f"{len(qr.rows)} rows", "_result": qr}

        if name == "ask_clarification":
            result.status, result.answer = "clarification", args.get("question", "")
            return "Question sent to the user.", {"action": "ask_clarification", "detail": result.answer}

        if name == "final_answer":
            result.status, result.answer, result.sql = "answer", args.get("answer", ""), args.get("sql", "")
            return "Answer sent.", {"action": "final_answer", "detail": result.answer}

        return f"ERROR: unknown tool {name}", {"action": name, "detail": "unknown tool"}
