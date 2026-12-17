# MCP server template

A starter MCP-style server: bearer-token auth (fails closed if no token is configured), one example tool, and a `/health` endpoint. Standard library only.

```bash
export MCP_AUTH_TOKEN=change-me
python server.py
curl -H "Authorization: Bearer $MCP_AUTH_TOKEN" -X POST localhost:8081/mcp \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
python -m unittest -v
```

Add tools to the `TOOLS` dict. For production, build on an official MCP SDK, use OAuth, and add rate limits and audit logging.
