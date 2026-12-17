# MCP — verified code inheritance for Coding Agents

`cr mcp` starts a zero-dependency **MCP (Model Context Protocol) stdio server** over a
`cr code-build` output directory. It lets an agent search historical code assets, read
their interface/evidence, and **re-run the original tests before inheriting them** —
without re-reading whole repositories and without a model grading itself.

## 5-minute workflow

```bash
# 1. Build verified assets from an old Python repository (tests must be stdlib-only today)
cr code-build path/to/repo --owner yourname --out runs/code-assets

# 2. Start the MCP stdio server (reads runs/code-assets/code-assets.json + bundles/)
cr mcp runs/code-assets
```

Register it in any MCP client (Claude Code, Claude Desktop, Cursor, Codex, …):

```json
{
  "mcpServers": {
    "compute-recycling": {
      "command": "cr",
      "args": ["mcp", "runs/code-assets"]
    }
  }
}
```

If `cr` is not on the client's PATH, use the absolute path or
`"command": "python", "args": ["-m", "compute_recycling", "mcp", "runs/code-assets"]`
with the repository checkout as working directory. Use an absolute `assets_dir` when
the client starts the server from another working directory.

## Tools

| Tool | Arguments | Behaviour |
|---|---|---|
| `recycle_search` | `query` (keywords), `lifecycle` = `tested` (default) \| `retired` \| `all`, `limit` ≤ 50 | Ranked matches with id, repo/path, tests, invariants, lines, purpose. **Defaults to tested assets only**, because only those passed their own oracle today. |
| `recycle_get` | `id` = asset id, name, or `<repo>/<path>` | Full IAS v0.1 record: entrypoints, invariants pinned by tests, oracle, verification evidence, sha256, provenance, licence, bundle path. |
| `recycle_verify` | `id` | Checks `implementation.sha256`, runs the stored bundle's original test file in a clean subprocess, records the result and persists the lifecycle: pass → stays `tested`; failure → `retired` plus a negative result. Returns `status`, `duration_s`, `tests_run`, `failed_tests`, `tokens` (always 0), `ran_at`. |
| `recycle_stats` | — | Totals: assets, tested/retired, tests pinned, lines, repositories, verification tokens (0). |

Protocol: newline-delimited JSON-RPC 2.0 (`initialize`, `notifications/initialized`, `ping`,
`tools/list`, `tools/call`) on stdin/stdout. Errors in a tool call are returned as
`isError: true` content; the server does not crash on malformed input or unknown tools.

## Example exchange

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05"}}
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"recycle_search","arguments":{"query":"score"}}}
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"recycle_get","arguments":{"id":"gh.greatbeing.geointel.analysis_score"}}}
{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"recycle_verify","arguments":{"id":"gh.greatbeing.geointel.analysis_score"}}}
```

A one-command check against your own build output (send all lines at once):

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"recycle_stats","arguments":{}}}' \
  | cr mcp runs/code-assets
```

## Guarantees and limits

- **Trust is earned by execution.** Success is the asset's own original test file exiting 0;
  the consumer model never grades itself. A failed re-verification retires the asset and
  keeps the negative result — it is never silently deleted.
- **Integrity first.** Re-verification uses `validate_code_asset(..., bundle_dir=...)`, which
  rejects a bundle whose implementation sha256 no longer matches the record.
- **Tested-only by default.** Inheriting requires the oracle to pass today; use
  `lifecycle: "all"` only for inspection.
- **Writes only to the assets directory** (`code-assets.json` atomic rewrite). It does not
  modify source repositories, promote retired assets back to tested, or upload data.
- **Not in scope (yet):** network transport, remote registries, automatic skill export,
  cross-repo search across several `code-assets.json` files, non-Python languages,
  third-party dependency locking. Licensing is recorded per asset; do not redistribute
  assets without a reuse-permitting licence.
- The MCP layer is a thin client of the registry: it does not itself measure recycling
  rates. Use `cr code-bench` (see [CODE-ASSETS.md](CODE-ASSETS.md)).
