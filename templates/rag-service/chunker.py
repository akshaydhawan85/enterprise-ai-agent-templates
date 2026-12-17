"""Split documents into overlapping chunks. Each chunk keeps its source and modality."""
from dataclasses import dataclass, field


@dataclass
class Chunk:
    doc_id: str
    index: int
    text: str
    modality: str = "text"  # "text" or "image" (image chunks hold a caption)
    meta: dict = field(default_factory=dict)


def chunk_text(doc_id: str, text: str, size: int = 500, overlap: int = 80, modality: str = "text") -> list[Chunk]:
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError("need size > 0 and 0 <= overlap < size")
    text = " ".join(text.split())
    chunks, start, i = [], 0, 0
    while start < len(text):
        piece = text[start:start + size]
        chunks.append(Chunk(doc_id, i, piece, modality))
        i += 1
        if start + size >= len(text):
            break
        start += size - overlap
    return chunks
