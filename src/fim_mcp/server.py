from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from functools import wraps
from inspect import signature
from typing import Any, Callable, Literal

import httpx

from mcp.server.fastmcp import FastMCP

from .client import TripwireApiError, TripwireClient, records_from_payload, summarize_records
from .config import MissingSettingsError, console_settings, load_config


mcp = FastMCP("fim-mcp")


def _client(console: str | None) -> TripwireClient:
    return TripwireClient(load_config(console))


def _result(data: Any, raw: bool, fields: tuple[str, ...]) -> Any:
    if raw:
        return data
    if isinstance(data, list) or isinstance(data, dict):
        return summarize_records(data, fields)
    return {"data": data}


def _reportable(tool: Callable[..., Any]) -> Callable[..., Any]:
    """Run a read against each named console, preserving single-console responses."""
    params = signature(tool)

    @wraps(tool)
    def run(*args: Any, **kwargs: Any) -> Any:
        arguments = params.bind(*args, **kwargs).arguments
        if (arguments.get("console") or "").strip().lower() != "all":
            return tool(*args, **kwargs)
        if arguments.get("method", "GET") != "GET":
            raise ValueError("Only GET requests support console='all'")

        names, _ = console_settings()
        raw = arguments.get("raw", False) or "method" in arguments
        counts = {}
        errors = {}
        items = []
        responses = {}
        with ThreadPoolExecutor(max_workers=min(8, len(names))) as pool:
            futures = {
                name: pool.submit(tool, **{**arguments, "console": name})
                for name in names
            }
            for name, future in futures.items():
                try:
                    data = future.result()
                except MissingSettingsError as exc:
                    errors[name] = str(exc)
                    continue
                except TripwireApiError as exc:
                    errors[name] = f"HTTP {exc.status_code}"
                    continue
                except httpx.TimeoutException:
                    errors[name] = "Request timed out"
                    continue
                except Exception as exc:
                    # Avoid including credentials or server response bodies in reports.
                    errors[name] = type(exc).__name__
                    continue

                records = records_from_payload(data)
                if records is None:
                    records = [data]
                counts[name] = len(records)
                if raw:
                    responses[name] = data
                else:
                    for record in records:
                        fields = record if isinstance(record, dict) else {"data": record}
                        items.append({**fields, "console": name})

        report = {
            "count": sum(counts.values()),
            "counts": counts,
            "errors": errors,
            "complete": not errors,
        }
        if raw:
            report["responses"] = responses
        else:
            report["items"] = items
        return report

    run.__doc__ = (tool.__doc__ or "") + (
        " Pass a console name or 'all' for a combined report (GET only)."
    )
    return run


@mcp.tool()
def te_list_consoles() -> dict[str, Any]:
    """List available console names and the default. Pass a name as console to other tools."""
    names, default = console_settings()
    return {"consoles": names, "default": default}


@mcp.tool()
@_reportable
def te_get_status(raw: bool = False, console: str | None = None) -> Any:
    """Get Tripwire Enterprise API and server status."""
    with_client = _client(console)
    try:
        data = with_client.get_status()
        return data if raw else {"status": data}
    finally:
        with_client.close()


@mcp.tool()
@_reportable
def te_list_nodes(
    filters: dict[str, Any] | None = None,
    summaries: bool = False,
    raw: bool = False,
    console: str | None = None,
) -> Any:
    """Search Tripwire nodes. Pass Tripwire query parameters in filters. Has failures reflects if node has failed to run a check/rule previously"""
    with_client = _client(console)
    try:
        data = with_client.list_nodes(filters, summaries=summaries)
        return _result(
            data,
            raw,
            ("id", "name", "type", "description", "ipAddresses", "hasFailures", "lastCheck"),
        )
    finally:
        with_client.close()


@mcp.tool()
@_reportable
def te_get_node(node_id: str, raw: bool = False, console: str | None = None) -> Any:
    """Get one Tripwire node by readable-key node ID."""
    with_client = _client(console)
    try:
        data = with_client.get_node(node_id)
        if raw:
            return data
        return summarize_records([data], ("id", "name", "type", "description", "ipAddresses", "tags"))
    finally:
        with_client.close()


@mcp.tool()
@_reportable
def te_get_policy_test_results(
    filters: dict[str, Any] | None = None,
    latest: bool = True,
    raw: bool = False,
    console: str | None = None,
) -> Any:
    """Search policy test results. Use filters for nodeId, state, policyTestName, paging, and other API parameters."""
    with_client = _client(console)
    try:
        data = with_client.list_policy_test_results(filters, latest=latest)
        return _result(
            data,
            raw,
            (
                "id",
                "state",
                "nodeId",
                "nodeLabel",
                "policyTestId",
                "policyTestName",
                "elementName",
                "creationTime",
            ),
        )
    finally:
        with_client.close()


@mcp.tool()
@_reportable
def te_get_policy_test_result(result_id: str, raw: bool = False, console: str | None = None) -> Any:
    """Get one policy test result by readable-key result ID."""
    with_client = _client(console)
    try:
        data = with_client.get_policy_test_result(result_id)
        if raw:
            return data
        return summarize_records(
            [data],
            ("id", "state", "nodeId", "nodeLabel", "policyTestId", "policyTestName", "elementName"),
        )
    finally:
        with_client.close()


@mcp.tool()
@_reportable
def te_list_versions(
    filters: dict[str, Any] | None = None,
    latest: bool = True,
    raw: bool = False,
    console: str | None = None,
) -> Any:
    """Search element versions. Use filters for nodeId, nodelabel (aka nodename), ruleName, isPromoted, severityRange, paging, and other API parameters."""
    with_client = _client(console)
    try:
        data = with_client.list_versions(filters, latest=latest)
        return _result(
            data,
            raw,
            (
                "id",
                "elementId",
                "elementName",
                "nodeId",
                "nodeLabel",
                "ruleName",
                "severity",
                "changeType",
                "isPromoted",
                "timeDetected",
            ),
        )
    finally:
        with_client.close()


@mcp.tool()
@_reportable
def te_get_version(version_id: str, raw: bool = False, console: str | None = None) -> Any:
    """Get one element version by readable-key version ID."""
    with_client = _client(console)
    try:
        data = with_client.get_version(version_id)
        if raw:
            return data
        return summarize_records(
            [data],
            ("id", "elementId", "elementName", "nodeId", "nodeLabel", "ruleName", "severity", "isPromoted"),
        )
    finally:
        with_client.close()


@mcp.tool()
@_reportable
def te_list_allowlist_software_results(
    filters: dict[str, Any] | None = None,
    raw: bool = False,
    console: str | None = None,
) -> Any:
    """Search allowlist software results. Use filters for node, software, paging, and other API parameters."""
    with_client = _client(console)
    try:
        data = with_client.list_allowlist_software_results(filters)
        return _result(
            data,
            raw,
            (
                "id",
                "nodeId",
                "nodeLabel",
                "name",
                "softwareName",
                "vendor",
                "version",
                "path",
                "status",
                "creationTime",
            ),
        )
    finally:
        with_client.close()


@mcp.tool()
@_reportable
def te_list_allowlist_open_port_results(
    filters: dict[str, Any] | None = None,
    raw: bool = False,
    console: str | None = None,
) -> Any:
    """Search allowlist open port results. Use filters for node, port, protocol, paging, and other API parameters."""
    with_client = _client(console)
    try:
        data = with_client.list_allowlist_open_port_results(filters)
        return _result(
            data,
            raw,
            (
                "id",
                "nodeId",
                "nodeLabel",
                "port",
                "protocol",
                "address",
                "processName",
                "serviceName",
                "status",
                "creationTime",
            ),
        )
    finally:
        with_client.close()


@mcp.tool()
@_reportable
def te_list_allowlist_user_results(
    filters: dict[str, Any] | None = None,
    raw: bool = False,
    console: str | None = None,
) -> Any:
    """Search allowlist user results. Use filters for node, user, paging, and other API parameters."""
    with_client = _client(console)
    try:
        data = with_client.list_allowlist_user_results(filters)
        return _result(
            data,
            raw,
            (
                "id",
                "nodeId",
                "nodeLabel",
                "userName",
                "username",
                "name",
                "uid",
                "gid",
                "homeDirectory",
                "shell",
                "status",
                "creationTime",
            ),
        )
    finally:
        with_client.close()


@mcp.tool()
@_reportable
def te_list_allowlist_service_results(
    filters: dict[str, Any] | None = None,
    raw: bool = False,
    console: str | None = None,
) -> Any:
    """Search allowlist service results. Use filters for node, service, paging, and other API parameters."""
    with_client = _client(console)
    try:
        data = with_client.list_allowlist_service_results(filters)
        return _result(
            data,
            raw,
            (
                "id",
                "nodeId",
                "nodeLabel",
                "name",
                "serviceName",
                "displayName",
                "state",
                "startMode",
                "path",
                "status",
                "creationTime",
            ),
        )
    finally:
        with_client.close()


@mcp.tool()
def te_promote_versions(
    version_ids: list[str],
    approval_id: str,
    comment: str,
    custom_property_type_id: str,
    raw: bool = False,
    console: str | None = None,
) -> Any:
    """Submit a Tripwire element version promotion request."""
    with_client = _client(console)
    try:
        data = with_client.promote_versions(
            version_ids=version_ids,
            approval_id=approval_id,
            comment=comment,
            custom_property_type_id=custom_property_type_id,
        )
        if raw:
            return data
        return summarize_records([data], ("id", "status", "creationTime", "completionTime", "statusMessage"))
    finally:
        with_client.close()


@mcp.tool()
@_reportable
def te_get_promote_request(request_id: str, raw: bool = False, console: str | None = None) -> Any:
    """Get status for a Tripwire element version promotion request."""
    with_client = _client(console)
    try:
        data = with_client.get_promote_request(request_id)
        if raw:
            return data
        return summarize_records([data], ("id", "status", "creationTime", "completionTime", "statusMessage"))
    finally:
        with_client.close()


@mcp.tool()
@_reportable
def te_api_request(
    method: Literal["GET", "POST", "PUT", "DELETE", "PATCH"],
    path: str,
    query: dict[str, Any] | None = None,
    body: Any | None = None,
    console: str | None = None,
) -> Any:
    """Call any Tripwire Enterprise API endpoint under /api/v1."""
    with_client = _client(console)
    try:
        return with_client.request(method, path, query=query, body=body)
    finally:
        with_client.close()


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
