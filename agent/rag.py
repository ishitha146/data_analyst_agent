"""RAG over the table documentation: chunk, embed, store in Chroma, search.

RAG (retrieval-augmented generation) means: before the model writes SQL, we
find the few pieces of documentation that matter for the question and put
them in front of it. The model then works from facts about this database
(column meanings, join keys, business rules) instead of guessing.

Steps
-----
1. Chunk     each table file is one chunk; business_rules.md is split into
             one chunk per rule (each "## " section).
2. Embed     turn every chunk into a vector of numbers. Texts with similar
             meaning get vectors that point in similar directions.
3. Store     put the vectors in a Chroma collection (a vector database).
4. Search    embed the question the same way and ask Chroma for the chunks
             whose vectors are closest (cosine distance).

Two embedders are provided, so they can be compared (eval/retrieval_eval.py):
  GeminiEmbedder  a neural embedding model through the API (default)
  TfidfEmbedder   word-count vectors (TF-IDF), no API needed; also used in tests
"""

import glob
import hashlib
import os

import chromadb
from openai import OpenAI
from sklearn.feature_extraction.text import TfidfVectorizer

from .config import settings

DOCS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
CHROMA_DIR = os.path.join(os.path.dirname(DOCS_DIR), ".chroma")


# ---------------------------------------------------------------------------
# 1. Chunking
# ---------------------------------------------------------------------------
def load_chunks(docs_dir: str = DOCS_DIR) -> list[dict]:
    """Return a list of {"id", "text"} chunks."""
    chunks = []
    for path in sorted(glob.glob(os.path.join(docs_dir, "tables", "*.md"))):
        name = os.path.splitext(os.path.basename(path))[0]
        with open(path, encoding="utf-8") as f:
            chunks.append({"id": f"table:{name}", "text": f.read().strip()})

    with open(os.path.join(docs_dir, "business_rules.md"), encoding="utf-8") as f:
        sections = f.read().split("\n## ")[1:]  # skip the file title
    for section in sections:
        title, _, body = section.partition("\n")
        slug = title.strip().lower().replace(" ", "_")
        chunks.append({"id": f"rule:{slug}", "text": f"Business rule: {title.strip()}\n{body.strip()}"})
    return chunks


# ---------------------------------------------------------------------------
# 2. Embedding
# ---------------------------------------------------------------------------
class GeminiEmbedder:
    """Neural embeddings through an OpenAI-compatible embeddings API."""

    name = "gemini"

    def __init__(self, model: str = settings.embedding_model):
        self.client = OpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url or None)
        self.model = model

    def embed(self, texts: list[str]) -> list[list[float]]:
        response = self.client.embeddings.create(model=self.model, input=texts)
        return [item.embedding for item in response.data]


class TfidfEmbedder:
    """TF-IDF vectors: a word's weight is high if it is frequent in this text
    but rare across all chunks. Matches on shared words only, not meaning."""

    name = "tfidf"

    def __init__(self, corpus: list[str]):
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2),
                                          sublinear_tf=True).fit(corpus)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self.vectorizer.transform(texts).toarray().tolist()


# ---------------------------------------------------------------------------
# 3 and 4. Store and search
# ---------------------------------------------------------------------------
class DocStore:
    """Chroma collection of documentation chunks with a search method."""

    def __init__(self, embedder=None, persist: bool = True):
        self.chunks = load_chunks()
        self.embedder = embedder or GeminiEmbedder()
        client = chromadb.PersistentClient(path=CHROMA_DIR) if persist else chromadb.EphemeralClient()

        # The collection name includes a hash of the docs, so editing a doc
        # file automatically builds a fresh index instead of using a stale one.
        digest = hashlib.md5("".join(c["text"] for c in self.chunks).encode()).hexdigest()[:8]
        name = f"docs_{self.embedder.name}_{digest}"
        self.collection = client.get_or_create_collection(
            name=name, metadata={"hnsw:space": "cosine"}, embedding_function=None)
        if self.collection.count() != len(self.chunks):
            self._build()

    def _build(self) -> None:
        texts = [c["text"] for c in self.chunks]
        self.collection.upsert(ids=[c["id"] for c in self.chunks], documents=texts,
                               embeddings=self.embedder.embed(texts))

    def search(self, query: str, k: int = 3) -> list[dict]:
        """The k chunks closest in meaning to the query, best first."""
        result = self.collection.query(query_embeddings=self.embedder.embed([query]), n_results=k)
        return [{"id": i, "text": doc, "distance": round(dist, 4)}
                for i, doc, dist in zip(result["ids"][0], result["documents"][0], result["distances"][0])]


def tfidf_store() -> DocStore:
    """A DocStore that needs no API key (in memory, TF-IDF vectors)."""
    corpus = [c["text"] for c in load_chunks()]
    return DocStore(embedder=TfidfEmbedder(corpus), persist=False)
