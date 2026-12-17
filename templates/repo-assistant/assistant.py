"""Answer questions about a repository with file:line citations.

Retrieval is keyword/identifier based (BM25-style) so it runs with no dependencies;
swap `search` for embeddings or a code-aware retriever, and `llm` for a real model.
"""
import math
import re
from collections import Counter
from typing import Callable

from indexer import CodeChunk, index_repo

TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def tokens(text: str) -> list[str]:
    out = []
    for t in TOKEN.findall(text):
        parts = re.sub(r"([a-z])([A-Z])", r"\1 \2", t).replace("_", " ").lower().split()
        out.extend(parts)
    return out


class RepoAssistant:
    def __init__(self, root: str, llm: Callable[[str], str] | None = None):
        self.chunks: list[CodeChunk] = index_repo(root)
        self.tf = [Counter(tokens(c.path + " " + c.text)) for c in self.chunks]
        self.df = Counter(t for tf in self.tf for t in tf)
        self.avg = (sum(sum(tf.values()) for tf in self.tf) / len(self.tf)) if self.tf else 1
        self.llm = llm

    def search(self, query: str, k: int = 5) -> list[tuple[float, CodeChunk]]:
        n, scores = len(self.chunks), []
        q = set(tokens(query))
        for tf, chunk in zip(self.tf, self.chunks):
            length, s = sum(tf.values()) or 1, 0.0
            for t in q:
                if t in tf:
                    idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                    s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * length / self.avg))
            if s > 0:
                scores.append((s, chunk))
        scores.sort(key=lambda x: x[0], reverse=True)
        return scores[:k]

    def ask(self, question: str, k: int = 5) -> dict:
        hits = self.search(question, k)
        if not hits:
            return {"answer": "I couldn't find anything relevant in this repository.", "citations": []}
        cites = [c.ref for _, c in hits]
        if self.llm:
            ctx = "\n\n".join(f"[{c.ref}]\n{c.text}" for _, c in hits)
            answer = self.llm(f"Answer from the code excerpts only; cite refs.\n\n{ctx}\n\nQUESTION: {question}")
        else:
            answer = "Most relevant locations: " + ", ".join(cites)
        return {"answer": answer, "citations": cites}


if __name__ == "__main__":
    import sys
    root, q = sys.argv[1], " ".join(sys.argv[2:])
    print(RepoAssistant(root).ask(q))
