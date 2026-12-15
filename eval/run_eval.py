"""Run the test questions through three agent setups and compare accuracy.

Setups
  baseline   schema names only; first SQL error ends the run
  rag        + search_docs (RAG over table docs and business rules)
  full       + self-correction of failed SQL + query plan checks (the final agent)

Run:  python -m eval.run_eval                 # all three setups
      python -m eval.run_eval --setup full    # just one
      python -m eval.run_eval --rescore       # re-score saved answers, no API calls

Writes reports/eval_results.md and reports/eval_details.json.
"""

import argparse
import json
import os
import time

import yaml

from agent.agent import AgentConfig, DataAnalystAgent
from agent.llm import LLMClient
from agent.rag import DocStore
from agent.sql_tools import run_query
from eval.scoring import is_correct

SETUPS = {
    "baseline": AgentConfig(use_rag=False, self_correct=False, plan_check=False),
    "rag": AgentConfig(use_rag=True, self_correct=False, plan_check=False),
    "full": AgentConfig(use_rag=True, self_correct=True, plan_check=True),
}
DETAILS = "reports/eval_details.json"


def load_questions() -> list[dict]:
    with open("eval/questions.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def run_setup(name: str, questions: list[dict], docs) -> list[dict]:
    llm = LLMClient()
    agent = DataAnalystAgent(llm=llm, docs=docs if SETUPS[name].use_rag else None, config=SETUPS[name])
    out = []
    for q in questions:
        gold = run_query(q["gold_sql"]).rows if q.get("gold_sql") else None
        try:
            res = agent.ask(q["question"]).to_dict()
        except Exception as e:  # API failure counts as a wrong answer, but is recorded
            res = {"status": "failed", "answer": f"error: {e}", "sql": "", "rows": [],
                   "columns": [], "steps": [], "sql_errors": 0, "seconds": 0}
        ok = is_correct(q, res, gold)
        out.append({"setup": name, "id": q["id"], "expect": q["expect"], "correct": ok,
                    "status": res["status"], "answer": res["answer"][:400], "sql": res["sql"],
                    "columns": res["columns"], "rows": res["rows"][:50],
                    "steps": len(res["steps"]), "sql_errors": res["sql_errors"],
                    "used_docs": any(s["action"] == "search_docs" for s in res["steps"]),
                    "seconds": res["seconds"]})
        print(f"  {name:<8} {q['id']}  {'OK ' if ok else 'XX '} {res['status']:<13} "
              f"steps={len(res['steps'])} sql_errors={res['sql_errors']}")
    tokens = llm.tokens_used
    for r in out:
        r["tokens_setup_total"] = tokens
    return out


def summarize(details: list[dict]) -> str:
    lines = ["# Evaluation results\n",
             "25 test questions (22 with one correct answer, 3 ambiguous ones where the right move "
             "is to ask for clarification). An answer counts as correct when its result rows match "
             "the result of a hand-written gold query.\n",
             "| Setup | Correct | Answer questions | Clarification questions | Avg steps | "
             "SQL errors | Avg seconds |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for name in SETUPS:
        rows = [d for d in details if d["setup"] == name]
        if not rows:
            continue
        ans = [r for r in rows if r["expect"] == "answer"]
        cla = [r for r in rows if r["expect"] == "clarification"]
        lines.append(
            f"| {name} | {sum(r['correct'] for r in rows)}/{len(rows)} "
            f"({100 * sum(r['correct'] for r in rows) / len(rows):.0f}%) | "
            f"{sum(r['correct'] for r in ans)}/{len(ans)} | {sum(r['correct'] for r in cla)}/{len(cla)} | "
            f"{sum(r['steps'] for r in rows) / len(rows):.1f} | {sum(r['sql_errors'] for r in rows)} | "
            f"{sum(r['seconds'] for r in rows) / len(rows):.1f} |")
    lines += ["", "## Per question", "", "| Question | " + " | ".join(SETUPS) + " |",
              "| --- | " + " | ".join("---" for _ in SETUPS) + " |"]
    for q in load_questions():
        cells = []
        for name in SETUPS:
            hit = [d for d in details if d["setup"] == name and d["id"] == q["id"]]
            cells.append(("yes" if hit[0]["correct"] else "no") if hit else "")
        lines.append(f"| {q['id']}: {q['question']} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def rescore() -> None:
    """Apply the current scoring rules to the saved answers."""
    with open(DETAILS) as f:
        details = json.load(f)
    items = {q["id"]: q for q in load_questions()}
    gold = {q["id"]: run_query(q["gold_sql"]).rows for q in items.values() if q.get("gold_sql")}
    for d in details:
        d["correct"] = is_correct(items[d["id"]], d, gold.get(d["id"]))
    with open(DETAILS, "w") as f:
        json.dump(details, f, indent=1)
    report = summarize(details)
    with open("reports/eval_results.md", "w") as f:
        f.write(report)
    print(report.split("## Per question")[0])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--setup", choices=list(SETUPS), help="run one setup only")
    parser.add_argument("--rescore", action="store_true", help="re-score saved answers only")
    args = parser.parse_args()

    if args.rescore:
        rescore()
        return

    questions = load_questions()
    docs = DocStore()
    details = []
    if os.path.exists(DETAILS):  # keep results of setups not rerun this time
        with open(DETAILS) as f:
            details = json.load(f)
    for name in ([args.setup] if args.setup else list(SETUPS)):
        print(f"Running setup: {name}")
        start = time.time()
        new = run_setup(name, questions, docs)
        details = [d for d in details if d["setup"] != name] + new
        print(f"  done in {time.time() - start:.0f}s")
        os.makedirs("reports", exist_ok=True)
        with open(DETAILS, "w") as f:
            json.dump(details, f, indent=1)

    report = summarize(details)
    with open("reports/eval_results.md", "w") as f:
        f.write(report)
    print("\n" + report.split("## Per question")[0])


if __name__ == "__main__":
    main()
