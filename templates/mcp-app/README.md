# MCP App template

An MCP server whose tools return an **interactive view** that the chat client renders next to the answer, plus the parts a real app needs around it: a background job, per-user isolation and a safe way to hand over a file. The example is a support "export report" app: ask for tickets matching some filters, watch a progress bar, click Download. Standard library only; as in `mcp-server`, the production RS256 key path uses PyJWT.

It follows the **MCP Apps** extension (`io.modelcontextprotocol/ui`, SEP-1865, stable version **2026-01-26**), checked against the official [ext-apps](https://github.com/modelcontextprotocol/ext-apps) repository at commit `28501ce` (package 2.2.0). The base protocol is MCP 2025-11-25, and identity works exactly as in [`../mcp-server`](../mcp-server).

```bash
export MCP_JWT_ISSUER=https://idp.example.test MCP_JWT_AUDIENCE=support-export
export MCP_JWT_HS256_SECRET=$(python -c "import secrets; print(secrets.token_hex(32))")   # local only
export EXPORT_LINK_SECRET=$(python -c "import secrets; print(secrets.token_hex(32))")     # never commit one
export PUBLIC_BASE_URL=http://localhost:8082
python server.py                                   # serves on :8082

python -m unittest -v                              # 34 tests
docker build -t mcp-app . && docker run -p 8082:8082 -e MCP_JWT_ISSUER -e MCP_JWT_AUDIENCE \
  -e MCP_JWT_HS256_SECRET -e EXPORT_LINK_SECRET -e PUBLIC_BASE_URL mcp-app
```

## What it exposes

| Tool | Scope | Who can call it | Returns |
|---|---|---|---|
| `start_export(filters)` | `export:create` | model and view | Job id at once; the export runs on a background worker |
| `get_export_status(job_id)` | `export:read` | model and view | Status, progress, row counts; the view polls it |
| `get_download_link(job_id)` | `export:download` | view only (`visibility: ["app"]`) | A signed, single-use link, valid 5 minutes, in the result's `_meta` |

Filters: `status`, `priority`, `channel` (lists of allowed values) and `created_from` / `created_to` (dates). Unknown filters are refused, not ignored. Each user may have three exports running at once.

| Route | What it does |
|---|---|
| `POST /mcp` | JSON-RPC: `initialize`, `tools/list`, `tools/call`, `resources/list`, `resources/read` |
| `GET /downloads/<job_id>?exp=&nonce=&sig=` | Serves the CSV once to the holder of a valid link |
| `GET /health` | Liveness, no auth |

## How a tool gets a view

Each tool's `_meta.ui.resourceUri` names a `ui://` resource. The host reads it with `resources/read`, gets HTML with the MIME type `text/html;profile=mcp-app`, and renders it in a sandboxed iframe. The view and host then talk JSON-RPC 2.0 over `postMessage`: the view sends `ui/initialize`, the host pushes `ui/notifications/tool-input` and `ui/notifications/tool-result`, and the view can call `tools/call` (proxied to this server) and `ui/open-link`. [`widget.html`](widget.html) does all of this in plain JavaScript, with no SDK and no CDN.

ChatGPT's earlier Apps SDK links the same kind of view with different keys, so each tool carries both:

| | MCP Apps (2026-01-26) | ChatGPT Apps SDK (earlier form) |
|---|---|---|
| Tool → view | `_meta.ui.resourceUri` | `_meta["openai/outputTemplate"]` |
| Resource MIME type | `text/html;profile=mcp-app` | `text/html+skybridge` (so it is a second `ui://` URI for the same HTML) |
| Hidden from the model | `_meta.ui.visibility: ["app"]` | `_meta["openai/visibility"]: "private"` |
| Callable from the view | `"app"` in `visibility` | `_meta["openai/widgetAccessible"]: true` |
| Allowed origins | `_meta.ui.csp` (camelCase) | `_meta["openai/widgetCSP"]` (snake_case) |
| View ↔ host | `postMessage` JSON-RPC | `window.openai` (`callTool`, `openExternal`, `toolOutput`) |

The view tries the MCP Apps handshake first and falls back to `window.openai` only if the host does not answer. The mapping comes from the ext-apps migration guide and OpenAI's `openai-apps-sdk-examples` repository (commit `18cc38e`), whose newer examples already use the MCP Apps keys.

## One export, end to end

```mermaid
sequenceDiagram
  autonumber
  actor U as User
  participant H as Chat client (host)
  participant S as MCP server
  participant W as Background worker
  participant V as View (sandboxed iframe)

  U->>H: "Export this month's urgent tickets"
  H->>S: tools/call start_export (Bearer: user's JWT)
  S->>S: check token and scope export:create, validate filters
  S->>W: queue job (owner = token subject)
  S-->>H: job id + structuredContent + text fallback
  H->>S: resources/read ui://support-export/export-status.html
  H->>V: render the HTML (MCP App MIME type)
  V->>H: ui/initialize, then ui/notifications/initialized
  H->>V: ui/notifications/tool-result (job id, status)
  loop until the job finishes
    W->>W: write rows, update progress
    V->>H: tools/call get_export_status
    H->>S: proxied with the user's token
    S-->>V: progress (via host)
  end
  U->>V: click Download
  V->>H: tools/call get_download_link (app-only tool)
  S-->>V: _meta.download.url (HMAC-signed, 5 min, single use)
  V->>H: ui/open-link url
  H->>U: open the link in the browser
  U->>S: GET /downloads/job_id?exp&nonce&sig
  S->>S: verify signature for the job's owner, expiry, then spend the nonce
  S-->>U: CSV (attachment, no-store)
```

## Signed downloads

The signature is HMAC-SHA256 over `[purpose, job id, owner's subject, expiry, nonce]`. The subject is not in the URL: the server looks up the job's owner and recomputes the signature, so a link signed for anyone else does not verify. The key comes from `EXPORT_LINK_SECRET` (at least 32 bytes). Without it the server makes a random key at start-up and warns: fine for development, but links then die on restart and do not work across replicas.

| Attempt | Result |
|---|---|
| Valid link, first use | 200, `text/csv`, `Content-Disposition: attachment`, `Cache-Control: no-store` |
| Same link again | 410, reason `used` |
| After 5 minutes | 410, reason `expired` |
| Any edited part (signature, expiry, nonce, job id) or a missing field | 403 |
| Signed for another user, or longer-lived than the server ever issues | 403 |
| Presented with another user's bearer token | 403, reason `wrong_user`; the link is not spent |
| Unknown job | 403, same response as a bad link |

Every attempt writes one audit line, and refusals record the reason. A refused attempt never spends the link; only a successful download does.

## Identity

Same as `../mcp-server`: every `/mcp` call needs a JWT issued to the user for this server, tools are listed only with their scope, a missing scope gets 403 `insufficient_scope`, and `auth.py` is a copy of that template's token check (a test fails if the two drift apart). Every job belongs to the token's subject. Asking for someone else's job gets the same "no export job with that id" as a job that does not exist, so ids reveal nothing.

## Security notes

- **The view is sandboxed, and its calls are untrusted.** The host renders the view in a sandboxed iframe, and a `tools/call` from the view looks exactly like one from the model. The server cannot tell them apart, so every call gets the same token, scope, argument and ownership checks. `visibility: ["app"]` keeps a tool out of the model's tool list, but it is enforced by the host, not by this server.
- **No tokens in the view.** The host holds the user's token and proxies the view's calls. The view never sees a bearer token, and nothing in it is a secret. The download link is a short-lived, single-use capability, kept out of the model-facing `content` and `structuredContent` and returned only in `_meta`.
- **CSP.** The resource declares empty `_meta.ui.csp` allowlists, so a compliant host blocks all external connections and assets. The HTML also carries its own restrictive `Content-Security-Policy` meta tag. The view loads nothing external and makes no network requests; it opens the download through the host (`ui/open-link`).
- **Tool results are data.** The view checks the shape of everything it receives (job id pattern, known statuses, progress clamped to 0-100), writes only with `textContent`, accepts messages only from `window.parent`, and only opens `http(s)` URLs. Exported cells that start with `=`, `+`, `-` or `@` are prefixed so a spreadsheet will not run them as formulas.
- **Links come from configuration.** URLs are built from `PUBLIC_BASE_URL`, never from the request's `Host` header.
- **Errors stay vague.** Unexpected failures return the exception type, never its message, so internals do not reach the model.

## How it was checked

- 34 unit and HTTP tests (`python -m unittest`, also run by `../../run_tests.sh` in CI).
- The official MCP Python SDK client (`mcp` 2.3.0): `initialize`, `tools/list` with `_meta.ui`, `resources/read`, `tools/call` with output-schema validation, then the download. That SDK ships the same constants in `mcp.server.apps`; this template does not depend on it.
- The view in headless Chromium, inside a sandboxed iframe, driven by a minimal host that speaks the 2026-01-26 messages: handshake, tool result, polling, `ui/open-link`, download, and both fallbacks (no `openLinks`; a `window.openai` stand-in).

It has **not** been run inside a production chat client.

## Before production

- Jobs and spent nonces live in memory, so they are lost on restart and not shared between replicas. Put both in shared storage (for nonces, an atomic set-if-absent with a time-to-live). The per-user job limit is also per process.
- Single-use links can be spent by link scanners that fetch URLs ahead of the user. Opening the link through the host avoids most of that; if you post links elsewhere, consider a confirm page.
- The server is stateless, so it does not remember whether a client said it supports MCP Apps. Every tool always returns a text fallback, as the spec requires. For hosts without views, also make a download path the model can use.
- MCP 2025-11-25 added an experimental tasks mechanism for long-running calls. This template uses a plain job id because every host supports that today.
- The draft MCP Apps spec adds `ui/download-file`, which would let the host save the file directly. The stable version has only `ui/open-link`.
- Add rate limits and ship the audit lines to durable storage.
