"""SQLite vector store with cosine search. Replace with a managed vector DB behind the same methods."""
import json
import sqlite3

from chunker import Chunk


def _cos(a, b):
    return sum(x * y for x, y in zip(a, b))  # vectors are L2-normalized


class SQLiteVectorStore:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS chunks (id INTEGER PRIMARY KEY, doc_id TEXT, idx INTEGER,"
            " modality TEXT, text TEXT, meta TEXT, vec TEXT)"
        )

    def add(self, chunks: list[Chunk], vectors: list[list[float]]) -> int:
        rows = [(c.doc_id, c.index, c.modality, c.text, json.dumps(c.meta), json.dumps(v)) for c, v in zip(chunks, vectors)]
        self.db.executemany("INSERT INTO chunks (doc_id, idx, modality, text, meta, vec) VALUES (?,?,?,?,?,?)", rows)
        self.db.commit()
        return len(rows)

    def delete_doc(self, doc_id: str) -> None:
        self.db.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
        self.db.commit()

    def search(self, qvec: list[float], k: int = 4) -> list[dict]:
        scored = []
        for doc_id, idx, modality, text, meta, vec in self.db.execute(
            "SELECT doc_id, idx, modality, text, meta, vec FROM chunks"
        ):
            scored.append({"doc_id": doc_id, "index": idx, "modality": modality, "text": text,
                           "meta": json.loads(meta), "score": _cos(qvec, json.loads(vec))})
        scored.sort(key=lambda r: r["score"], reverse=True)
        return scored[:k]

    def count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
