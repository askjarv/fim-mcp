from fortra_fim_mcp.config import TripwireConfig


def test_api_base_url_accepts_api_root() -> None:
    config = TripwireConfig("https://example.test/api", "user", "token")
    assert config.api_base_url == "https://example.test/api/v1"


def test_api_base_url_accepts_versioned_api_root() -> None:
    config = TripwireConfig("https://example.test/api/v1", "user", "token")
    assert config.api_base_url == "https://example.test/api/v1"


def test_api_base_url_accepts_server_root() -> None:
    config = TripwireConfig("https://example.test", "user", "token")
    assert config.api_base_url == "https://example.test/api/v1"
