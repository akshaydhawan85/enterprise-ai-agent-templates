"""Index a code repository into line-range chunks that can be cited as path:start-end."""
import os
from dataclasses import dataclass

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".terraform"}
SKIP_FILES = {".env"}
TEXT_EXT = {".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".java", ".rs", ".rb", ".md", ".txt", ".json",
            ".yaml", ".yml", ".toml", ".sh", ".tf", ".sql", ".html", ".css"}
MAX_FILE_BYTES = 200_000


@dataclass
class CodeChunk:
    path: str
    start: int  # 1-based, inclusive
    end: int
    text: str

    @property
    def ref(self) -> str:
        return f"{self.path}:{self.start}-{self.end}"


def iter_files(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name in SKIP_FILES or name.startswith(".env"):
                continue
            if os.path.splitext(name)[1].lower() in TEXT_EXT:
                full = os.path.join(dirpath, name)
                if os.path.getsize(full) <= MAX_FILE_BYTES:
                    yield full


def chunk_file(root: str, full: str, lines_per_chunk: int = 40, overlap: int = 5) -> list[CodeChunk]:
    try:
        lines = open(full, encoding="utf-8").read().splitlines()
    except (UnicodeDecodeError, OSError):
        return []
    rel = os.path.relpath(full, root)
    out, i = [], 0
    while i < len(lines):
        j = min(i + lines_per_chunk, len(lines))
        text = "\n".join(lines[i:j])
        if text.strip():
            out.append(CodeChunk(rel, i + 1, j, text))
        if j == len(lines):
            break
        i = j - overlap
    return out


def index_repo(root: str) -> list[CodeChunk]:
    chunks = []
    for f in iter_files(root):
        chunks.extend(chunk_file(root, f))
    return chunks
