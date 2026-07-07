from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import httpx

from .config import TripwireConfig


JsonObject = dict[str, Any]


class TripwireApiError(RuntimeError):
    def __init__(self, status_code: int, message: str, response: Any | None = None):
        super().__init__(f"Tripwire API returned HTTP {status_code}: {message}")
        self.status_code = status_code
        self.response = response


class TripwireClient:
    def __init__(self, config: TripwireConfig):
        self.config = config
        self._client = httpx.Client(
            base_url=config.api_base_url,
            auth=(config.username, config.api_token),
            verify=config.verify_ssl,
            timeout=config.timeout,
            headers={"Accept": "application/json"},
        )

    def close(self) -> None:
        self._client.close()

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: Any | None = None,
    ) -> Any:
        response = self._client.request(
            method.upper(),
            self._normalize_path(path),
            params=self._clean_query(query),
            json=body,
        )

        if response.status_code == 204:
            return {"status": "no_content"}

        payload = self._decode_response(response)
        if response.is_error:
            message = payload if isinstance(payload, str) else payload.get("message", payload)
            raise TripwireApiError(response.status_code, str(message), payload)
        return payload

    def get_status(self) -> Any:
        return self.request("GET", "/status")

    def list_nodes(self, filters: Mapping[str, Any] | None = None, *, summaries: bool = False) -> Any:
        return self.request("GET", "/nodes/summaries" if summaries else "/nodes", query=filters)

    def get_node(self, node_id: str) -> Any:
        return self.request("GET", f"/nodes/{node_id}")

    def list_policy_test_results(
        self, filters: Mapping[str, Any] | None = None, *, latest: bool = True
    ) -> Any:
        return self.request(
            "GET",
            "/policytestresults/latest" if latest else "/policytestresults",
            query=filters,
        )

    def get_policy_test_result(self, result_id: str) -> Any:
        return self.request("GET", f"/policytestresults/{result_id}")

    def list_versions(self, filters: Mapping[str, Any] | None = None, *, latest: bool = True) -> Any:
        return self.request("GET", "/versions/latest" if latest else "/versions", query=filters)

    def get_version(self, version_id: str) -> Any:
        return self.request("GET", f"/versions/{version_id}")

    def list_allowlist_software_results(self, filters: Mapping[str, Any] | None = None) -> Any:
        return self.request("GET", "/allowlists/softwareResults", query=filters)

    def list_allowlist_open_port_results(self, filters: Mapping[str, Any] | None = None) -> Any:
        return self.request("GET", "/allowlists/openPortResults", query=filters)

    def list_allowlist_user_results(self, filters: Mapping[str, Any] | None = None) -> Any:
        return self.request("GET", "/allowlists/userResults", query=filters)

    def list_allowlist_service_results(self, filters: Mapping[str, Any] | None = None) -> Any:
        return self.request("GET", "/allowlists/serviceResults", query=filters)

    def promote_versions(
        self,
        *,
        version_ids: list[str],
        approval_id: str,
        comment: str,
        custom_property_type_id: str,
    ) -> Any:
        body = {
            "requestData": {
                "versionIds": version_ids,
                "approvalId": approval_id,
                "comment": comment,
                "customPropertyTypeId": custom_property_type_id,
            }
        }
        return self.request("POST", "/versions/promoteRequests", body=body)

    def get_promote_request(self, request_id: str) -> Any:
        return self.request("GET", f"/versions/promoteRequests/{request_id}")

    @staticmethod
    def _normalize_path(path: str) -> str:
        if not path.startswith("/"):
            return f"/{path}"
        return path

    @staticmethod
    def _clean_query(query: Mapping[str, Any] | None) -> list[tuple[str, str]]:
        if not query:
            return []

        pairs: list[tuple[str, str]] = []
        for key, value in query.items():
            if value is None or value == "":
                continue
            if isinstance(value, bool):
                pairs.append((key, str(value).lower()))
            elif isinstance(value, (list, tuple, set)):
                for item in value:
                    if item is not None and item != "":
                        pairs.append((key, str(item)))
            else:
                pairs.append((key, str(value)))
        return pairs

    @staticmethod
    def _decode_response(response: httpx.Response) -> Any:
        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type:
            return response.json()
        if not response.text:
            return {}
        try:
            return response.json()
        except ValueError:
            return response.text


def summarize_records(data: Any, fields: tuple[str, ...]) -> JsonObject:
    records = _records_from_payload(data)
    if records is None:
        return {"data": data}

    return {
        "count": len(records),
        "items": [_select_fields(record, fields) for record in records],
    }


def _records_from_payload(data: Any) -> list[Any] | None:
    if isinstance(data, list):
        return data
    if not isinstance(data, dict):
        return None
    for key in (
        "items",
        "data",
        "results",
        "nodes",
        "versions",
        "policyTestResults",
        "softwareResults",
        "openPortResults",
        "userResults",
        "serviceResults",
    ):
        value = data.get(key)
        if isinstance(value, list):
            return value
    return None


def _select_fields(record: Any, fields: tuple[str, ...]) -> Any:
    if not isinstance(record, dict):
        return record
    selected = {field: record[field] for field in fields if field in record}
    return selected or record
