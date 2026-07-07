# fortra-fim-mcp

Local stdio MCP server for the Tripwire Enterprise REST API.

The first version wraps the core FIM workflows:

- list and fetch nodes
- get policy test results
- list and fetch element versions
- promote element versions
- check promote request status
- make a raw Tripwire API request for uncovered endpoints

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
Copy-Item .env.example .env
```

Edit `.env`:

```dotenv
TE_HOST=https://TECONSOLEHOST/api
TE_USERNAME=administrator
TE_API_TOKEN=replace-with-token
TE_VERIFY_SSL=false
TE_TIMEOUT=30
```

`TE_HOST` may point at either the API root (`https://server/api`) or the versioned API root (`https://server/api/v1`).

## Run

```powershell
python -m fortra_fim_mcp
```

For MCP clients that need a command:

```json
{
  "mcpServers": {
    "fortra-fim-mcp": {
      "command": "python",
      "args": ["-m", "fortra_fim_mcp"],
      "env": {
        "TE_HOST": "https://TECONSOLEHOST/api",
        "TE_USERNAME": "administrator",
        "TE_API_TOKEN": "replace-with-token",
        "TE_VERIFY_SSL": "false"
      }
    }
  }
}
```

If your Python user scripts directory is on PATH, the installed `fortra-fim-mcp` command works too.

## Tools

- `te_get_status`
- `te_list_nodes`
- `te_get_node`
- `te_get_policy_test_results`
- `te_get_policy_test_result`
- `te_list_versions`
- `te_get_version`
- `te_promote_versions`
- `te_get_promote_request`
- `te_api_request`

Most list tools accept a `filters` object. The keys map directly to Tripwire Enterprise query parameters, so filters such as `name`, `sub_name`, `nodeId`, `state`, `pageLimit`, and `pageStart` can be passed without code changes.

Set `raw: true` on wrapped tools to return the Tripwire JSON unchanged. The default response returns a smaller MCP-friendly summary plus a `count`.
