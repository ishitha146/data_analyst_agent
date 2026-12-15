"""Compare the two RAG embedders on finding the right documentation.

Each test question lists the doc chunks a good retriever should return. For
each embedder we search with the question and measure:

  hit@3     share of questions where at least one needed chunk is in the top 3
  recall@3  share of all needed chunks that appear in the top 3
  MRR       mean reciprocal rank: 1 if the first needed chunk is ranked 1st,
            1/2 if 2nd, and so on (higher is better)

Run:  python -m eval.retrieval_eval
"""

import yaml

from agent.rag import DocStore, GeminiEmbedder, TfidfEmbedder, load_chunks

K = 3


def score(store: DocStore, questions: list[dict]) -> dict:
    hits, recall, rr = 0, 0.0, 0.0
    for q in questions:
        ranked = [r["id"] for r in store.search(q["question"], k=len(store.chunks))]
        top = ranked[:K]
        needed = set(q["docs"])
        hits += bool(needed & set(top))
        recall += len(needed & set(top)) / len(needed)
        first = min(ranked.index(d) for d in needed) + 1
        rr += 1 / first
    n = len(questions)
    return {"hit@3": hits / n, "recall@3": recall / n, "MRR": rr / n}


def main() -> None:
    with open("eval/questions.yaml", encoding="utf-8") as f:
        questions = yaml.safe_load(f)
    corpus = [c["text"] for c in load_chunks()]
    rows = []
    for name, store in [("TF-IDF (word overlap)", DocStore(TfidfEmbedder(corpus), persist=False)),
                        ("Gemini embeddings", DocStore(GeminiEmbedder()))]:
        s = score(store, questions)
        rows.append((name, s))
        print(f"{name:<24} hit@3={s['hit@3']:.2f}  recall@3={s['recall@3']:.2f}  MRR={s['MRR']:.2f}")

    lines = ["# Retrieval comparison\n",
             f"{len(questions)} test questions, {len(corpus)} documentation chunks, top {K} returned.\n",
             "| Embedder | hit@3 | recall@3 | MRR |", "| --- | --- | --- | --- |"]
    lines += [f"| {n} | {s['hit@3']:.2f} | {s['recall@3']:.2f} | {s['MRR']:.2f} |" for n, s in rows]
    with open("reports/retrieval_results.md", "w") as f:
        f.write("\n".join(lines) + "\n")
    print("Saved reports/retrieval_results.md")


if __name__ == "__main__":
    main()
