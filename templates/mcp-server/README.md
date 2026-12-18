# MCP server template

A starter [Model Context Protocol](https://modelcontextprotocol.io) tool server that acts **for a user**, not for itself. Every request carries a JWT issued to that user for this server, and each tool needs its own scope. Standard library only. The production key path (RS256 from your IdP's JWKS) uses PyJWT.

| Check | What happens |
|---|---|
| No token, bad signature, wrong issuer, wrong audience, expired, `alg: none` | HTTP 401 with `WWW-Authenticate: Bearer error="invalid_token"` |
| No verification configured | Every call refused (fails closed) |
| `tools/list` | Lists only the tools the token's scopes allow |
| `tools/call` for a tool without its scope | HTTP 403 with `error="insufficient_scope", scope="..."`, so a client can ask the user for more |
| Every tool call | Gets the verified caller (`sub`, scopes); one JSON audit line on stderr |

```bash
# Local development: shared-secret HS256 (never in production)
export MCP_JWT_ISSUER=https://idp.example.test MCP_JWT_AUDIENCE=example-mcp
export MCP_JWT_HS256_SECRET=$(python -c "import secrets; print(secrets.token_hex(32))")
python server.py                                   # serves on :8081

# Production: RS256 keys from your IdP
pip install "pyjwt[crypto]"
export MCP_JWKS_URL=https://<your-idp>/.well-known/jwks.json   # plus MCP_JWT_ISSUER, MCP_JWT_AUDIENCE

python -m unittest -v
```

Scopes accept either the standard `scope` claim (space-separated) or `scp`. It speaks MCP versions 2025-11-25, 2025-06-18 and 2025-03-26 over streamable HTTP with JSON responses, and was checked with the official MCP Python client: `initialize`, `tools/list` filtered by scope, and `tools/call`.

Add tools to `TOOLS`, each with the scope it needs; the function receives the caller first. For the full pattern, where an agent and a gateway exchange the user's token for one minted for this server on every hop, see [governed-agent-platform](https://github.com/akshaydhawan85/governed-agent-platform). Before production, also add rate limits and ship the audit lines to durable storage.
