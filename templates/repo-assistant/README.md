# Repo assistant template

Ask questions about a codebase and get answers with `path:start-end` citations.

```
python3 assistant.py /path/to/repo "where is the invoice total calculated?"
python3 -m unittest -q
```

## How it works
1. `indexer.py` walks the repo, skips vendored/build folders and `.env` files, and splits files into overlapping line-range chunks.
2. `assistant.py` ranks chunks with BM25-style scoring over identifier words (`calculateInvoiceTotal` matches "calculate invoice total").
3. With an `llm` callable, the top chunks are sent as cited context; without one, it returns the most relevant locations.

## Extend it
Embedding-based or hybrid retrieval, language-aware chunking by function/class, a GitHub App that answers in pull requests, incremental re-indexing on push, and evals for retrieval quality (see `../../evals`).

## Safety notes
Secrets files are never indexed. If you send chunks to a hosted model, check your organization's policy on sending source code.
