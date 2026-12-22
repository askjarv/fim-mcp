# fim-mcp

Local stdio MCP server for the Tripwire Enterprise REST API.

The first version wraps the core FIM workflows:

- list and fetch nodes
- get policy test results
- list and fetch element versions
- explore allowlist software, open port, user, and service results
- promote element versions
- check promote request status
- make a raw Tripwire API request for uncovered endpoints

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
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

## Multiple Tripwire Enterprise consoles

One MCP server can connect to several consoles. Replace the single-console variables in `.env` or your MCP client's environment with settings like these.

```dotenv
TE_CONSOLES=east,west
TE_EAST_HOST=https://east.example.com/api
TE_EAST_USERNAME=east-service
TE_EAST_API_TOKEN=replace-with-east-token
TE_WEST_HOST=https://west.example.com/api
TE_WEST_USERNAME=west-service
TE_WEST_API_TOKEN=replace-with-west-token
TE_WEST_TIMEOUT=60
```

Use letters, digits and underscores for console names. Names are case-insensitive. Use uppercase names in environment variable keys. Each console needs its own host, username and API token. Optional per-console settings such as `TE_EAST_VERIFY_SSL` and `TE_EAST_TIMEOUT` default to true and 30 seconds. When `TE_CONSOLES` is set, the server ignores unprefixed connection settings.

Call `te_list_consoles` to see the names and default without contacting Tripwire. Every other tool takes a top-level `console` argument. For example, call `te_list_nodes` with

```json
{"console": "west", "filters": {"pageLimit": 10}}
```

Use a console name to target one server. Keep the same console when using IDs from earlier calls, including promotion request IDs.

With multiple consoles, omitting `console` raises an error unless you set `TE_DEFAULT_CONSOLE=east` or another configured name. The default also applies to writes. An unknown name always raises an error. A single configured console is selected automatically. Existing single-console setups without `TE_CONSOLES` continue to work under the name `default`.

For faster node inventory queries, pass `summaries: true` to `te_list_nodes`. Omit it when you need full node details.

### Reports across all consoles

Pass `"console": "all"` to a read tool to query every configured console in parallel (up to eight at once). For example, use these arguments with `te_list_nodes` to report nodes with failed checks.

```json
{"console": "all", "filters": {"hasFailures": true, "pageLimit": 100}}
```

An example response when one console is unavailable looks like this.

```json
{
  "complete": false,
  "count": 1,
  "counts": {"east": 1},
  "errors": {"west": "Request timed out"},
  "items": [{"console": "east", "id": "123", "name": "web01", "hasFailures": true}]
}
```

Check `complete` before interpreting totals. It means every console responded successfully. Filters and pagination apply independently to each console. Counts cover returned records on the requested page only. For status and other single-object responses, each successful result counts once. IDs may repeat across consoles.

With `raw: true` or `te_api_request` using GET, the report contains `responses` keyed by console instead of `items`, preserving the original payloads. Single-console calls retain their existing formats. The reserved name `all` cannot be a default or a target for promotions or non-GET API requests.

## Run

```powershell
python -m fim_mcp
```

For MCP clients that need a command:

```json
{
  "mcpServers": {
    "fim-mcp": {
      "command": "python",
      "args": ["-m", "fim_mcp"],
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

If your Python user scripts directory is on PATH, the installed `fim-mcp` command works too.

## Use with Codex

Codex reads MCP server definitions from `config.toml` in your Codex home directory. On Windows this is usually:

```text
C:\Users\<you>\.codex\config.toml
```

After running the setup steps above, add this to that file. Use the full path to the virtual environment Python for the repo:

```toml
[mcp_servers.fim-mcp]
command = 'C:\path\to\fim-mcp\.venv\Scripts\python.exe'
args = ['-m', 'fim_mcp']
startup_timeout_sec = 30

[mcp_servers.fim-mcp.env]
TE_HOST = 'https://TECONSOLEHOST/api'
TE_USERNAME = 'administrator'
TE_API_TOKEN = 'replace-with-token'
TE_VERIFY_SSL = 'false'
TE_TIMEOUT = '30'
```

For multiple consoles, keep the command and arguments above. If you configured `.env` in the editable checkout, omit the entire `[mcp_servers.fim-mcp.env]` block. Otherwise, replace that block with the following example and supply your own hosts and tokens.

```toml
[mcp_servers.fim-mcp.env]
TE_CONSOLES = 'east,west'
TE_EAST_HOST = 'https://east.example.com/api'
TE_EAST_USERNAME = 'east-service'
TE_EAST_API_TOKEN = 'replace-with-east-token'
TE_WEST_HOST = 'https://west.example.com/api'
TE_WEST_USERNAME = 'west-service'
TE_WEST_API_TOKEN = 'replace-with-west-token'
```

Restart the MCP server after changing settings. Call `te_list_consoles` to check the names, then call `te_get_status` with `{"console":"all"}` to verify access. Keep tokens private and never commit your `.env` file.

If you install the package somewhere already on PATH, you can use the console script instead:

```toml
[mcp_servers.fim-mcp]
command = 'fim-mcp'
args = []
startup_timeout_sec = 30

[mcp_servers.fim-mcp.env]
TE_HOST = 'https://TECONSOLEHOST/api'
TE_USERNAME = 'administrator'
TE_API_TOKEN = 'replace-with-token'
TE_VERIFY_SSL = 'false'
TE_TIMEOUT = '30'
```

Restart Codex, or start a new Codex session, after editing `config.toml`. To verify the server is available, ask Codex to list Tripwire Enterprise nodes or call `te_get_status`. If the server starts correctly, Codex will have access to the `te_*` tools listed below.

## Tools

- `te_list_consoles`
- `te_get_status`
- `te_list_nodes`
- `te_get_node`
- `te_get_policy_test_results`
- `te_get_policy_test_result`
- `te_list_versions`
- `te_get_version`
- `te_list_allowlist_software_results`
- `te_list_allowlist_open_port_results`
- `te_list_allowlist_user_results`
- `te_list_allowlist_service_results`
- `te_promote_versions`
- `te_get_promote_request`
- `te_api_request`

Most list tools accept a `filters` object. The keys map directly to Tripwire Enterprise query parameters, so filters such as `name`, `sub_name`, `nodeId`, `state`, `pageLimit`, and `pageStart` can be passed without code changes.

Set `raw: true` on wrapped tools to return the Tripwire JSON unchanged. The default response returns a smaller MCP-friendly summary plus a `count`.

## Live reporting check

With at least two consoles configured, run this read-only check from the activated virtual environment. It queries status and compares up to five node IDs per console from the summaries endpoint with the combined report. Run it when node ordering is stable.

```powershell
python -m pip install -e ".[dev]"
$env:RUN_TE_LIVE = "1"
try { python -m pytest tests/test_live.py -q -s } finally { Remove-Item Env:RUN_TE_LIVE }
```
