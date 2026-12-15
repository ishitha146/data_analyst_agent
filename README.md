# 🤖 Data Analyst Agent: Natural Language Analytics

**AI agent served through a REST API that answers plain-English questions about a MySQL database, using RAG over table documentation, read-only SQL with self-correction, and query plan checks**


## 📘 Overview

**Data Analyst Agent** lets you ask questions such as *"Which product categories brought in the most revenue?"* or *"What share of delivered orders arrived late?"* and get an answer backed by a real SQL query on a real database.

The agent is a language model in a loop with four tools. At each step it decides whether to search the database documentation, run a read-only SQL query, ask the user to clarify, or give the final answer. Its code checks every query for safety and speed before running it, feeds errors back so the model can fix its own SQL, and records every step so you can see how it reached the answer.

This project was built to learn the core ideas behind AI agents (tool calling, the agent loop, embeddings, vector search, RAG, self-correction and evaluation) by implementing each one in plain, readable Python. Each idea is explained with its code location in [CONCEPTS.md](CONCEPTS.md).


## 🎯 Problem Statement

Business users have questions about their data but cannot write SQL. Language models can write SQL, but on their own they:

* Do not know what the columns of a particular database mean or how the business defines a metric.
* Can write queries that are wrong, slow, or even destructive.
* Guess when a question is ambiguous instead of asking.
* Give no way to check how they got an answer.

**Data Analyst Agent** addresses this by:

* Retrieving the relevant table documentation and business rules before writing SQL (RAG).
* Allowing only read-only queries, through a read-only database user, with time and row limits.
* Checking each query's plan with `EXPLAIN` and refusing very slow ones.
* Letting the model read SQL errors and correct its query.
* Asking for clarification on ambiguous questions.
* Returning the SQL, the rows and a step-by-step trace with every answer.


## 💡 Objective

Build a working natural-language analytics agent end to end, and measure what each technique adds by testing it with and without RAG and self-correction on a fixed set of questions.


## ⚙️ Technology Stack

| Category | Tool / Platform |
| --- | --- |
| Language | **Python** |
| Database | **MySQL** (Olist data, 8 tables, about 550k rows) |
| LLM | **OpenAI-compatible API** with **Google Gemini** (`gemini-3.5-flash-lite`, free tier) |
| Embeddings | **Gemini embeddings** (`gemini-embedding-001`), TF-IDF baseline |
| Vector database | **Chroma** |
| SQL safety | **sqlglot** parser, read-only MySQL user, `EXPLAIN` plan checks |
| API | **FastAPI** + Uvicorn |
| UI | **Streamlit** |
| Testing | **pytest** |
| Development | **Claude Code** |


## 🏗️ Architecture

```mermaid
flowchart TB
    U[User] --> UI["Streamlit page<br/>app.py"]
    UI -->|POST /ask| API["FastAPI service<br/>api/main.py"]
    API --> AG

    subgraph AG["Agent loop: agent/agent.py"]
        direction TB
        LLM["LLM client<br/>agent/llm.py"]
        DEC{"Model chooses<br/>next action"}
        T1["search_docs"]
        T2["run_sql"]
        T3["ask_clarification"]
        T4["final_answer"]
        LLM --> DEC
        DEC --> T1
        DEC --> T2
        DEC --> T3
        DEC --> T4
        T1 -->|doc chunks| LLM
        T2 -->|rows or error| LLM
    end

    LLM <-->|tool calls| GEM[("Gemini API<br/>OpenAI-compatible")]

    subgraph RAG["RAG: agent/rag.py"]
        DOCS["docs/<br/>8 table docs + business rules"] --> CH["Chunk + embed"]
        CH --> VDB[("Chroma<br/>vector store")]
    end
    T1 --> VDB
    CH <-->|embeddings| GEM

    subgraph SQL["Safe SQL: agent/sql_tools.py"]
        C1["1. sqlglot read-only check"] --> C2["2. EXPLAIN plan check"] --> C3["3. Run as read-only user<br/>5 s limit, 200 rows"]
    end
    T2 --> C1
    C3 --> DB[("MySQL<br/>olist database")]
    C2 --> DB

    T3 --> API
    T4 --> API
```

The FastAPI service owns one agent. For each question the agent loop calls the model, runs whichever tool the model chose, and sends the result back, until the model gives an answer or asks a question. RAG and SQL execution are separate modules, so each can be tested on its own.


## 📂 Dataset

[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) on Kaggle: about 100k orders placed between 2016 and 2018 on the Olist marketplace, with customers, sellers, products, items, payments and reviews. Eight of its tables are loaded into MySQL with primary keys, foreign keys and indexes (`db/schema.sql`). A zipped copy is in `data/olist.zip`.

| Table | Rows | What one row is |
| --- | --- | --- |
| orders | 99,441 | an order |
| customers | 99,441 | a customer per order |
| order_items | 112,650 | an item in an order |
| order_payments | 103,886 | a payment for an order |
| order_reviews | 99,224 | a review of an order |
| products | 32,951 | a product |
| sellers | 3,095 | a seller |
| product_category_translation | 73 | a category name in Portuguese and English |


## 🔁 Workflow Explanation


### **1️ load the database**

`db/load_data.py` creates the `olist` database from `db/schema.sql`, loads the eight CSV files, and creates the `agent_readonly` MySQL user with SELECT rights only.


### **2️ write the documentation**

`docs/tables/` describes each table: what one row is, what each column means, how to join it, and its traps. `docs/business_rules.md` defines metrics such as revenue, average order value, repeat customers and late deliveries.


### **3️ build the RAG index**

`agent/rag.py` splits the docs into 16 chunks (one per table, one per business rule), turns each into an embedding vector with Gemini, and stores them in Chroma. The index is saved in `.chroma/` and rebuilt automatically when a doc changes.


### **4️ receive a question**

The Streamlit page sends the question to `POST /ask` on the FastAPI service, which passes it to the agent.


### **5️ decide the next action**

The agent sends the system prompt, the question and the four tool definitions to Gemini. The model replies with a tool call: `search_docs`, `run_sql`, `ask_clarification` or `final_answer`.


### **6️ search the documentation**

For `search_docs`, the agent embeds the model's search text and returns the 3 closest chunks from Chroma. The model now knows, for example, that revenue counts only delivered orders and that category names need translating.


### **7️ run SQL safely**

For `run_sql`, `agent/sql_tools.py` parses the query with sqlglot and allows only a single SELECT. It runs `EXPLAIN` and refuses queries estimated to read over 10 million rows. It then runs the query as the read-only user with a 5 second limit and returns up to 200 rows.


### **8️ self-correct**

If the query fails, the error message goes back to the model as the tool result. The model reads it, fixes the query and tries again, up to 3 times.


### **9️ answer or ask**

The model ends with `final_answer` (answer text plus the SQL used) or with `ask_clarification` when the question is ambiguous. The API returns the status, answer, SQL, rows and every step taken.


## 🔁 Flow Diagram

```mermaid
flowchart LR
    Q[Question] --> M{Model decides}
    M -->|search_docs| R[RAG: Chroma top 3 chunks]
    R --> M
    M -->|run_sql| S[Read-only check]
    S --> P[EXPLAIN plan check]
    P -->|too slow| M
    P --> X[Run query]
    X -->|error| M
    X -->|rows| M
    M -->|ask_clarification| C[Question to user]
    M -->|final_answer| A[Answer + SQL + rows + steps]
```


## 🧠 How the Agent Makes Decisions

The model decides each step itself, guided by the system prompt (`agent/prompts.py`) and the tool descriptions:

* It searches the docs before writing SQL, to learn column meanings and metric definitions.
* It writes one SELECT query and reads the rows or the error that comes back.
* It asks for clarification only when the ambiguity changes the answer, such as "last month" in a dataset that ends in 2018.
* It finishes with the answer and the exact SQL behind it.

A typical run is three steps:

```
1 search_docs   "revenue product categories english"  -> rule:product_categories, table:product_category_translation, rule:revenue
2 run_sql       SELECT t.product_category_name_english, SUM(i.price) ... WHERE o.order_status = 'delivered' ...
3 final_answer  "health_beauty R$ 1,233,131.72, watches_gifts R$ 1,166,176.98, bed_bath_table R$ 1,023,434.76"
```


## 📊 Results

25 test questions (`eval/questions.yaml`): 22 with one correct answer checked against a hand-written gold query, and 3 ambiguous ones where the right move is to ask. Each setup adds one technique. Full tables are in [reports/eval_results.md](reports/eval_results.md).

| Setup | What it has | Correct | Data questions | Ambiguous questions |
| --- | --- | --- | --- | --- |
| baseline | schema names only | 17/25 (68%) | 16/22 | 1/3 |
| rag | + documentation search (RAG) | 24/25 (96%) | 22/22 | 2/3 |
| **full** | **+ self-correction + plan checks** | **25/25 (100%)** | **22/22** | **3/3** |

What the numbers show:

* **RAG is what moves accuracy.** Every baseline miss was a definition the schema cannot tell you: it counted `customer_id` instead of people, included freight and undelivered orders in revenue, and guessed what "last month" meant instead of asking.
* **Self-correction and plan checks did not change the score in this run**, because the model wrote valid, fast SQL for every question (0 SQL errors). The one difference between *rag* and *full* is the ambiguous question "Show me the best products", where the model sometimes asks and sometimes picks a definition; an earlier run gave the opposite result. Treat the two as equal on accuracy. In that earlier run, self-correction did matter once: the RAG-only setup sent two SQL statements at once and was stopped, while the full agent can retry.
* **Model output varies a little between runs** even at temperature 0, so expect a question or two to change on a rerun.

Retrieval quality on the same 25 questions ([reports/retrieval_results.md](reports/retrieval_results.md)):

| Embedder | hit@3 | recall@3 | MRR |
| --- | --- | --- | --- |
| TF-IDF (word overlap) | 0.92 | 0.85 | 0.83 |
| **Gemini embeddings** | **1.00** | **0.91** | **0.93** |

Gemini embeddings found at least one needed document for every question and ranked it higher, because they match meaning ("arrived late" finds the delivery-date rule) where TF-IDF needs shared words.

Safety checks, tested directly (`tests/test_agent.py`, 19 tests passing): DELETE, UPDATE, DROP, INSERT, `SELECT ... INTO OUTFILE`, `FOR UPDATE` and multiple statements are refused; a join with no join condition (about 12 billion estimated row reads) and a join on unindexed city names (about 286 million) are stopped by the plan check.


## ⚙️ **Setup Steps**

1. **Install Python 3.10+ and MySQL 8.**

2. **Clone the repository and install libraries:**

   ```bash
   git clone https://github.com/ishitha146/data_analyst_agent.git
   cd data_analyst_agent
   pip install -r requirements.txt
   ```

3. **Get a free Gemini API key** at [aistudio.google.com](https://aistudio.google.com) → *Get API key*.

4. **Create the `.env` file:**

   * Copy `.env.example` to `.env`.
   * Fill in your MySQL root password, a password for the read-only user, and your Gemini key.
   * `.env` is ignored by git, so the key is never committed.

5. **Load the database:**

   ```bash
   python db/load_data.py
   ```

   This creates the `olist` database, loads about 550k rows (under a minute) and creates the read-only user.

---

## 🚀 **How to Use**

1. **Start the API:**

   ```bash
   uvicorn api.main:app
   ```

   Interactive API docs open at `http://localhost:8000/docs`.

2. **Open the Streamlit page** in a second terminal:

   ```bash
   streamlit run app.py
   ```

3. **Ask a question**, or pick an example, and click **Ask**. You see the answer, the data table, the SQL and each step the agent took.

4. **Or call the API directly:**

   ```bash
   curl -X POST localhost:8000/ask -H "Content-Type: application/json" \
        -d '{"question": "Which state has the most customers?"}'
   ```

5. **Run the tests and evaluations:**

   ```bash
   pytest                               # 19 unit tests, no API key needed
   python -m eval.retrieval_eval        # TF-IDF vs Gemini embeddings
   python -m eval.run_eval              # 25 questions x 3 setups
   ```


## 📤 Output

`POST /ask` returns JSON. This is a real response from the running API:

```json
{
  "status": "answer",
  "answer": "The state with the most customers is São Paulo (SP) with 40,302 unique customers.",
  "sql": "SELECT customer_state, COUNT(DISTINCT customer_unique_id) AS unique_customers FROM customers GROUP BY customer_state ORDER BY unique_customers DESC LIMIT 1",
  "columns": ["customer_state", "unique_customers"],
  "rows": [["SP", 40302]],
  "steps": [
    {"step": 1, "action": "search_docs", "detail": ["table:customers", "rule:states", "rule:repeat_customers"]},
    {"step": 2, "action": "run_sql", "ok": true, "detail": "1 rows"},
    {"step": 3, "action": "final_answer", "detail": "The state with the most customers is São Paulo (SP) with 40,302 unique customers."}
  ],
  "sql_errors": 0,
  "seconds": 19.01
}
```

Each step also carries its input (the search text or the SQL), left out here for space. The documentation told the agent to count people with `customer_unique_id`; counting `customer_id` would give 41,746.

`status` is `answer`, `clarification` (the answer field holds the question for the user) or `failed`.


## 🧩 Workflow Summary

| Step | Function |
| --- | --- |
| Data loading | Olist CSVs into MySQL with keys, indexes and a read-only user |
| Documentation | Table docs and business rules written for retrieval |
| RAG index | 16 chunks embedded with Gemini and stored in Chroma |
| Agent loop | Model chooses search, SQL, clarification or answer at each step |
| Safe SQL | Read-only parse check, EXPLAIN plan check, read-only user, limits |
| Self-correction | SQL errors returned to the model for a retry |
| API and UI | FastAPI `/ask` endpoint and a Streamlit page |
| Evaluation | 25 questions, three setups, result-based scoring |


## 🔒 Error Handling & Stability

* **Destructive SQL:** anything other than one SELECT is refused before reaching MySQL, and the database user can only read anyway.
* **Slow queries:** refused after an `EXPLAIN` estimate, with a hint the model can act on; every query also has a 5 second limit.
* **SQL errors:** returned to the model for up to 3 corrections, then the run stops cleanly with status `failed`.
* **Endless loops:** at most 8 steps per question.
* **Rate limits:** the LLM client retries with growing waits on HTTP 429 and 503, which free tiers return often.
* **Bad input:** the API validates requests and returns HTTP 422 for an empty or one-letter question.
* **Secrets:** the API key and passwords live only in `.env`, which git ignores.


## 📈 Future Enhancements

* **Conversation memory:** follow-up questions such as "and for 2017?".
* **Charts:** draw a chart when the result is a time series or a ranking.
* **Larger test set:** more questions, and repeated runs to measure variance.
* **Query caching:** reuse answers to repeated questions.


## 🏁 Conclusion

**Data Analyst Agent** turns plain-English questions into safe, checked SQL and explains how it got each answer. Building it one piece at a time, and testing with and without each piece, showed where each technique earns its place: RAG supplies the business definitions the schema cannot, the safety layers keep the database protected whatever the model writes, and self-correction and clarification handle the cases where a first attempt is not enough.
