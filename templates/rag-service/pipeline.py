"""Ingest and query. Answers always carry citations; with no relevant context the answer says so."""
from typing import Callable, Optional

from chunker import Chunk, chunk_text
from embeddings import Embedder, HashingEmbedder
from store import SQLiteVectorStore

Captioner = Callable[[bytes], str]  # image bytes -> caption (plug in a vision model)
LLM = Callable[[str], str]          # prompt -> answer (plug in a language model)


def extractive_llm(prompt: str) -> str:
    """Offline stand-in: returns the first context passage. Replace with a real model call."""
    marker = "CONTEXT:\n"
    ctx = prompt.split(marker, 1)[-1].split("\n\nQUESTION:", 1)[0]
    return ctx.strip().split("\n")[0] if ctx.strip() else ""


class RagPipeline:
    def __init__(self, store: Optional[SQLiteVectorStore] = None, embedder: Optional[Embedder] = None,
                 llm: LLM = extractive_llm, captioner: Optional[Captioner] = None, min_score: float = 0.05):
        self.store = store or SQLiteVectorStore()
        self.embedder = embedder or HashingEmbedder()
        self.llm, self.captioner, self.min_score = llm, captioner, min_score

    def ingest_text(self, doc_id: str, text: str, **kw) -> int:
        self.store.delete_doc(doc_id)  # re-ingest replaces
        chunks = chunk_text(doc_id, text, **kw)
        return self.store.add(chunks, self.embedder.embed([c.text for c in chunks]))

    def ingest_image(self, doc_id: str, data: bytes) -> int:
        if not self.captioner:
            raise RuntimeError("no captioner configured for image ingestion")
        caption = self.captioner(data)
        chunk = Chunk(doc_id, 0, caption, modality="image")
        self.store.delete_doc(doc_id)
        return self.store.add([chunk], self.embedder.embed([caption]))

    def query(self, question: str, k: int = 4) -> dict:
        hits = [h for h in self.store.search(self.embedder.embed([question])[0], k) if h["score"] >= self.min_score]
        if not hits:
            return {"answer": "I don't have enough information to answer that.", "citations": []}
        context = "\n".join(f"[{i + 1}] {h['text']}" for i, h in enumerate(hits))
        prompt = ("Answer using only the context. Cite sources as [n].\n"
                  f"CONTEXT:\n{context}\n\nQUESTION: {question}")
        return {"answer": self.llm(prompt),
                "citations": [{"n": i + 1, "doc_id": h["doc_id"], "chunk": h["index"],
                               "modality": h["modality"], "score": round(h["score"], 3)} for i, h in enumerate(hits)]}
