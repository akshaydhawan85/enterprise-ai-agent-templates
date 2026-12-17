# RAG service template

A small, dependency-free retrieval-augmented generation service you can run, read in ten minutes, and then swap parts of.

```
ingest:  text/image -> chunker -> embedder -> SQLite vector store
query:   question -> embedder -> top-k search -> prompt with numbered context -> LLM -> answer + citations
```

## Why it is built this way
- **Everything behind small interfaces**: `Embedder`, the store methods, `LLM` and `Captioner` are plain callables/protocols. Replace the hashing embedder with a real model, SQLite with a managed vector database, and the stub LLM with your provider, without touching the pipeline.
- **Multimodal**: images enter as captions produced by a pluggable `Captioner` (a vision model), so text and images share one index and are cited with their modality.
- **Honest answers**: below a relevance threshold the service says it doesn't have enough information instead of guessing.
- **Citations always**: every answer lists the documents and chunks it used.

## Run
```
python3 -m unittest -q          # tests
PORT=8080 python3 server.py     # API
curl -s localhost:8080/ingest -d '{"doc_id":"a","text":"..."}'
curl -s localhost:8080/query  -d '{"question":"..."}'
```

## Make it production-ready (not included)
Real embeddings, a managed vector store, auth on the API, chunking by document structure, reranking, evals for retrieval quality (see `../../evals`), and access control per document.
