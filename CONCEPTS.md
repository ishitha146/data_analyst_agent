# Concepts

This guide explains how the agent works from the inside. Each section covers one idea and shows where it lives in the code.

## 1. The big picture

A user asks a question in plain English, such as "Which product categories brought in the most revenue?". The agent has to turn that into a correct SQL query, run it safely, and explain the answer.

A plain language model cannot do this alone. It does not know this database, it cannot run queries, and it will make things up. So we give it three things:

1. Tools it can call: search the documentation, run SQL, ask the user, give the answer.
2. Documentation it can search (RAG), so it knows what the columns mean and how metrics are defined.
3. A loop, so it can look something up, try a query, see the result or the error, and try again.

That combination (model + tools + loop) is what "agent" means here.

## 2. Tool calling (function calling)

Code: `agent/prompts.py` (`tool_definitions`) and `agent/llm.py`.

We send the model a list of tools, each with a name, a description and a JSON schema for its arguments. The model does not run anything. It replies with a request such as:

```json
{"name": "run_sql", "arguments": "{\"query\": \"SELECT COUNT(*) FROM orders\"}"}
```

Our code runs the tool and sends the result back as a message with role `tool`. The model reads it and decides the next step.

The descriptions matter: the model chooses a tool by reading them. "Search the database documentation: table descriptions, column meanings, join keys and business rules" is what makes it call `search_docs` before writing revenue SQL.

## 3. The agent loop

Code: `agent/agent.py` (`DataAnalystAgent.ask`).

```
messages = [system prompt, user question]
repeat up to 8 times:
    reply = model(messages, tools)
    if reply has no tool call: treat the text as the answer, stop
    for each tool call in the reply:
        run the tool, append the result to messages
        if the tool was final_answer or ask_clarification: stop
```

At each step the model decides between four actions: `search_docs`, `run_sql`, `ask_clarification` and `final_answer`. A typical trace is search docs → run SQL → final answer (3 steps). The step limit stops a confused model from looping forever.

Each step is recorded (action, input, short result) and returned with the answer, so the Streamlit page can show exactly what the agent did.

## 4. Embeddings

Code: `agent/rag.py` (`GeminiEmbedder`, `TfidfEmbedder`).

An embedding turns text into a list of numbers (a vector). The embedding model is trained so that texts with similar meaning get vectors pointing in similar directions. "arrived late" and "delivered after the estimated date" end up close together even though they share few words.

We compare two embedders:

- TF-IDF: counts words, weighting words that are frequent in one text but rare overall. Free and fast, but only matches shared words.
- Gemini embeddings (`gemini-embedding-001`, 3,072 numbers per text): a neural model that captures meaning.

Similarity is measured with cosine distance: 0 means same direction (very similar), larger means less similar.

## 5. Vector database (Chroma)

Code: `agent/rag.py` (`DocStore`).

Chroma stores each documentation chunk with its vector and finds the closest vectors to a query vector quickly (it uses an HNSW index, a graph that lets it skip most comparisons). We store the index on disk in `.chroma/`, named with a hash of the docs, so editing a doc automatically rebuilds the index instead of serving stale vectors.

## 6. RAG (retrieval-augmented generation)

Code: `agent/rag.py`, `docs/`, used by the `search_docs` tool.

RAG = before generating, retrieve relevant text and give it to the model. Steps:

1. Chunk: each table document is one chunk, and each business rule (revenue, repeat customers, late deliveries...) is one chunk. 16 chunks in total. Small, single-topic chunks make retrieval precise.
2. Embed every chunk and store it in Chroma.
3. At question time, embed the question and fetch the 3 closest chunks.
4. The chunks go back to the model as the result of `search_docs`.

Why it matters here: this database has traps that the schema alone does not reveal.

- Revenue should count only delivered orders and only item prices.
- `customer_id` changes with every order; real people are `customer_unique_id`.
- Category names are in Portuguese and need a translation table.
- "Last month" is ambiguous because the data ends in 2018.

The evaluation shows the effect: without the docs the agent used price + freight and included undelivered orders, so it got the revenue questions wrong.

Retrieval quality on the 25 test questions:

| Embedder | hit@3 | recall@3 | MRR |
| --- | --- | --- | --- |
| TF-IDF | 0.92 | 0.85 | 0.83 |
| Gemini embeddings | 1.00 | 0.91 | 0.93 |

hit@3 = share of questions where at least one needed chunk is in the top 3. recall@3 = share of all needed chunks found. MRR = average of 1/rank of the first needed chunk.

## 7. Safe SQL execution

Code: `agent/sql_tools.py`.

Never trust SQL written by a model. Three layers:

1. Parse check with sqlglot: exactly one statement, and it must be a SELECT (or WITH / UNION of selects). INSERT, UPDATE, DELETE, DROP, `SELECT ... INTO OUTFILE`, `FOR UPDATE` and multiple statements are refused before reaching MySQL.
2. Read-only MySQL user (`agent_readonly`, only SELECT granted), plus a read-only session.
3. A time limit on every query (5 seconds) and a cap of 200 rows returned.

## 8. Query plan checks

Code: `agent/sql_tools.py` (`check_query_plan`).

Before running a query we run `EXPLAIN`, which shows how MySQL plans to execute it without running it. For each table access MySQL estimates how many rows it will read. Inside one SELECT, joins are nested loops, so the estimates multiply.

- `orders` joined to `order_items` on the indexed `order_id`: about 100k reads, fine.
- `order_items` joined to `order_payments` with no join condition: about 12 billion reads. Refused, with a message telling the model to add the join condition.
- `customers` joined to `sellers` on city name (no index): about 286 million reads. Refused, with a hint to join on an indexed key.

The limit is 10 million estimated rows. The refusal message goes back to the model, which can rewrite the query.

## 9. Self-correction

Code: `agent/agent.py`.

When `run_sql` fails, the error text (for example `Unknown column 'order_total'` or "Send exactly one SQL statement") is returned to the model as the tool result. Because the model sees the error, it can fix the query and call `run_sql` again. We allow up to 3 failed queries per question.

With self-correction switched off, the first error ends the run. In an early evaluation run, the RAG-only setup lost one question this way: the model sent two SQL statements at once and was stopped, where the full agent could have retried. In the final run Gemini wrote valid SQL for every question, so self-correction never fired. It is a safety net, and the evaluation honestly shows it did not change the score on this test set.

## 10. Asking for clarification

Some questions have no single right answer: "What were our sales last month?" (the data ends in 2018), "How did we do this year?", "Show me the best products" (best by what?). A good analyst asks. The system prompt tells the model to call `ask_clarification` when ambiguity changes the answer, and not to ask when a sensible default exists. The evaluation checks both sides: ambiguous questions should get a question back, and clear ones should not.

## 11. Evaluation

Code: `eval/questions.yaml`, `eval/scoring.py`, `eval/run_eval.py`.

25 test questions: 22 with a hand-written gold SQL query and 3 ambiguous ones. We compare results, not SQL text, because two different queries can both be correct. The gold query runs on the database, and every gold row must appear in the agent's result (numbers within 0.5%, percentages also match fractions, text ignoring case).

Three setups switch one idea on at a time, which is an ablation study:

| Setup | What it has |
| --- | --- |
| baseline | schema names only, no docs, no retries |
| rag | + search_docs (RAG) |
| full | + self-correction + query plan checks |

Final run:

| Setup | Correct |
| --- | --- |
| baseline | 17/25 (68%) |
| rag | 24/25 (96%) |
| full | 25/25 (100%) |

RAG accounts for the gain: the baseline missed every question that depends on a definition from the docs. The one rag-vs-full difference is the ambiguous "Show me the best products", where the model sometimes asks and sometimes chooses a definition; it flipped the other way in an earlier run. So rag and full are effectively equal on accuracy here. Model output varies a little between runs even at temperature 0. Full results: [reports/eval_results.md](reports/eval_results.md).

One lesson from building it: my first scorer marked a correct answer as wrong because the agent listed all categories instead of just the top one. Checking every failure by hand before trusting a metric caught that.

## 12. FastAPI REST API

Code: `api/main.py`.

The agent is served over HTTP so any client can use it:

- `POST /ask` with `{"question": "..."}` returns status, answer, SQL, rows and the step trace as JSON.
- `GET /health` checks the database connection.
- `GET /tables` lists tables and row counts.
- `POST /search_docs` shows what RAG retrieves for a query.

Pydantic models validate input (a one-letter question returns HTTP 422). FastAPI generates interactive docs at `/docs`.

## 13. Provider choice

The code uses the OpenAI Python library, but the base URL points to Google Gemini's OpenAI-compatible endpoint, whose free tier needs no card. Switching to OpenAI or another compatible provider is a change in `.env` only. The model is `gemini-3.5-flash-lite`, chosen because it answered tool calls in under a second on the free tier. `LLMClient` retries with growing waits on HTTP 429 (rate limit) and 503 (busy), which free tiers return often.

## 14. Code map

| Concept | File | Function or class |
| --- | --- | --- |
| Database schema, indexes, foreign keys | db/schema.sql | |
| Loading data, read-only user | db/load_data.py | `main` |
| Chunking, embeddings, Chroma, search | agent/rag.py | `load_chunks`, `GeminiEmbedder`, `TfidfEmbedder`, `DocStore` |
| Read-only check | agent/sql_tools.py | `check_read_only` |
| Query plan check | agent/sql_tools.py | `check_query_plan` |
| Tool definitions and system prompt | agent/prompts.py | `tool_definitions`, `system_prompt` |
| Model calls and retries | agent/llm.py | `LLMClient` |
| Agent loop, self-correction, clarification | agent/agent.py | `DataAnalystAgent.ask` |
| REST API | api/main.py | `ask`, `health` |
| Evaluation and scoring | eval/run_eval.py, eval/scoring.py | `run_setup`, `is_correct` |
| Retrieval comparison | eval/retrieval_eval.py | `score` |
