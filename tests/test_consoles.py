import asyncio
import base64
import os

import httpx
import pytest

from fim_mcp import config, server


@pytest.fixture(autouse=True)
def environment(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda: None)
    for key in list(os.environ):
        if key.startswith("TE_"):
            monkeypatch.delenv(key)
    for prefix, name in [("TE_", "legacy"), ("TE_EAST_", "east"), ("TE_WEST_", "west")]:
        monkeypatch.setenv(prefix + "HOST", f"https://{name}.test")
        monkeypatch.setenv(prefix + "USERNAME", name)
        monkeypatch.setenv(prefix + "API_TOKEN", f"{name}-secret")


def test_legacy_and_single_named_console(monkeypatch):
    assert config.load_config() == config.load_config("default")
    assert config.load_config().host == "https://legacy.test"
    monkeypatch.setenv("TE_CONSOLES", "east")
    assert config.load_config().host == "https://east.test"


def test_discovery_and_selection(monkeypatch):
    monkeypatch.setenv("TE_CONSOLES", "East, west")
    assert server.te_list_consoles() == {"consoles": ["east", "west"], "default": None}
    with pytest.raises(ValueError, match="Select a console"):
        server.te_promote_versions(["v"], "id", "comment", "type")
    monkeypatch.setenv("TE_DEFAULT_CONSOLE", "WEST")
    monkeypatch.setenv("TE_WEST_TIMEOUT", "12")
    monkeypatch.setenv("TE_WEST_VERIFY_SSL", "false")
    assert config.load_config() == config.TripwireConfig(
        "https://west.test", "west", "west-secret", False, 12
    )
    assert config.load_config("east").verify_ssl
    for target in ("unknown", "", "default"):
        with pytest.raises(ValueError):
            config.load_config(target)
    monkeypatch.delenv("TE_EAST_API_TOKEN")
    with pytest.raises(RuntimeError, match="TE_EAST_API_TOKEN"):
        config.load_config("east")


@pytest.mark.parametrize("names", ["", "east,", "east,EAST", "east,west.prod"])
def test_invalid_names(monkeypatch, names):
    monkeypatch.setenv("TE_CONSOLES", names)
    with pytest.raises(ValueError, match="TE_CONSOLES"):
        config.load_config()


def test_invalid_default(monkeypatch):
    monkeypatch.setenv("TE_CONSOLES", "east,west")
    monkeypatch.setenv("TE_DEFAULT_CONSOLE", "other")
    with pytest.raises(ValueError, match="TE_DEFAULT_CONSOLE"):
        config.load_config()


def test_routing(monkeypatch):
    monkeypatch.setenv("TE_CONSOLES", "east,west")
    monkeypatch.setenv("TE_DEFAULT_CONSOLE", "east")
    requests = []

    def capture(self, request):
        requests.append(request)
        return httpx.Response(200, json={"id": "1"}, request=request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", capture)
    server.te_get_status()
    server.te_promote_versions(["v"], "id", "comment", "type", console="west")
    server.te_api_request("GET", "/nodes", console="east")
    assert [str(r.url) for r in requests] == [
        "https://east.test/api/v1/status",
        "https://west.test/api/v1/versions/promoteRequests",
        "https://east.test/api/v1/nodes",
    ]
    for request, name in zip(requests, ["east", "west", "east"]):
        auth = base64.b64encode(f"{name}:{name}-secret".encode()).decode()
        assert request.headers["authorization"] == f"Basic {auth}"


def test_mcp_schemas():
    tools = {tool.name: tool.inputSchema for tool in asyncio.run(server.mcp.list_tools())}
    tools.pop("te_list_consoles")
    for schema in tools.values():
        assert "console" in schema["properties"]
        assert "console" not in schema.get("required", [])


def test_parallel_report(monkeypatch):
    from threading import Barrier

    monkeypatch.setenv("TE_CONSOLES", "east,west")
    barrier = Barrier(2, timeout=5)

    def capture(self, request):
        barrier.wait()
        assert request.url.params["pageLimit"] == "2"
        rows = [{"id": "same"}] if request.url.host == "east.test" else [{"id": "same"}, {"id": "2"}]
        return httpx.Response(200, json={"nodes": rows}, request=request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", capture)
    report = server.te_list_nodes({"pageLimit": 2}, console="ALL")
    assert report == {
        "count": 3,
        "counts": {"east": 1, "west": 2},
        "complete": True,
        "errors": {},
        "items": [
            {"id": "same", "console": "east"},
            {"id": "same", "console": "west"},
            {"id": "2", "console": "west"},
        ],
    }
    raw = server.te_api_request("GET", "/nodes", {"pageLimit": 2}, console="all")
    assert raw["counts"] == report["counts"]
    assert raw["responses"]["east"] == {"nodes": [{"id": "same"}]}


def test_partial_report(monkeypatch):
    monkeypatch.setenv("TE_CONSOLES", "east,west")

    def capture(self, request):
        if request.url.host == "west.test":
            return httpx.Response(403, json={"message": "secret"}, request=request)
        return httpx.Response(200, json=[], request=request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", capture)
    report = server.te_list_versions(console="all")
    assert report["counts"] == {"east": 0}
    assert report["errors"] == {"west": "HTTP 403"}
    assert not report["complete"]


def test_all_errors(monkeypatch):
    monkeypatch.setenv("TE_CONSOLES", "east,west")

    def timeout(self, request):
        raise httpx.ReadTimeout("timeout")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", timeout)
    report = server.te_get_status(console="all")
    assert not report["complete"]
    assert report["counts"] == {}
    assert report["errors"] == dict.fromkeys(["east", "west"], "Request timed out")


def test_no_broadcast_writes(monkeypatch):
    monkeypatch.setenv("TE_CONSOLES", "east,west")
    monkeypatch.setenv("TE_DEFAULT_CONSOLE", "east")
    monkeypatch.setattr(server, "TripwireClient", lambda config: pytest.fail("unexpected request"))
    for method in ("POST", "PUT", "DELETE", "PATCH"):
        with pytest.raises(ValueError, match="GET"):
            server.te_api_request(method, "/nodes", console="all")
    with pytest.raises(ValueError, match="Select a console"):
        server.te_promote_versions(["v"], "id", "comment", "type", console="all")
    monkeypatch.setenv("TE_CONSOLES", "east,All")
    with pytest.raises(ValueError, match="reserved"):
        config.load_config()
