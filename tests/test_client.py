from fim_mcp.client import TripwireClient, summarize_records


def test_clean_query_expands_lists_and_booleans() -> None:
    assert TripwireClient._clean_query(
        {"name": ["alpha", "beta"], "hasFailures": False, "empty": None}
    ) == [
        ("name", "alpha"),
        ("name", "beta"),
        ("hasFailures", "false"),
    ]


def test_summarize_records_selects_known_fields() -> None:
    summary = summarize_records(
        [{"id": "1", "name": "node-a", "secret": "ignored"}],
        ("id", "name"),
    )
    assert summary == {"count": 1, "items": [{"id": "1", "name": "node-a"}]}


def test_summarize_records_recognizes_allowlist_result_payloads() -> None:
    summary = summarize_records(
        {"softwareResults": [{"id": "software-1", "name": "curl", "secret": "ignored"}]},
        ("id", "name"),
    )
    assert summary == {"count": 1, "items": [{"id": "software-1", "name": "curl"}]}
