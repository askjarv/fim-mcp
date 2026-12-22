"""Run with RUN_TE_LIVE=1 to compare read-only reports on configured consoles."""

import os

import pytest

from fim_mcp.server import te_get_status, te_list_consoles, te_list_nodes


@pytest.mark.skipif(os.getenv("RUN_TE_LIVE") != "1", reason="requires live Tripwire consoles")
def test_live_reports():
    names = te_list_consoles()["consoles"]
    assert len(names) >= 2
    status = te_get_status(console="all")
    assert status["complete"], status["errors"]
    assert status["counts"] == dict.fromkeys(names, 1)

    filters = {"pageLimit": 5}
    report = te_list_nodes(console="all", filters=filters, summaries=True)
    assert report["complete"], report["errors"]
    assert report["count"] == sum(report["counts"].values()) == len(report["items"])
    for name in names:
        single = te_list_nodes(console=name, filters=filters, summaries=True)
        combined = [item for item in report["items"] if item["console"] == name]
        assert report["counts"][name] == single["count"] == len(combined)
        assert [item["id"] for item in combined] == [item["id"] for item in single["items"]]
        print(f"{name}: matched {len(combined)} nodes")
