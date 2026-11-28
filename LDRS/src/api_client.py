import json
import os
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class LegalAPIClient:
    """Optional external legal search client used as a fallback to local retrieval.

    Configure it through environment variables:
    - LEGAL_API_URL: full search endpoint URL
    - LEGAL_API_KEY: optional bearer/token/API key value
    - LEGAL_API_QUERY_PARAM: query parameter name for the search text (default: query)
    - LEGAL_API_TIMEOUT: request timeout in seconds (default: 10)

    This client is intentionally flexible because different legal APIs expose
    different request/response shapes.
    """

    def __init__(self):
        self.api_url = os.getenv("LEGAL_API_URL", "").strip()
        self.api_key = os.getenv("LEGAL_API_KEY", os.getenv("INDIAN_KANOON_API_KEY", "579b464db66ec23bdd00000198b3d218516b4f45430024f2ecef8130")).strip()
        self.query_param = os.getenv("LEGAL_API_QUERY_PARAM", "query").strip() or "query"
        self.timeout = float(os.getenv("LEGAL_API_TIMEOUT", "10"))

    @property
    def enabled(self) -> bool:
        return bool(self.api_url)

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        if not self.enabled:
            return []

        params = {
            self.query_param: query,
            "top_k": top_k,
        }

        headers = {
            "Accept": "application/json",
            "User-Agent": "LDRS/1.0",
        }

        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        try:
            url = self.api_url
            query_string = urlencode(params)
            separator = "&" if "?" in url else "?"
            request = Request(f"{url}{separator}{query_string}", headers=headers)
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            return []

        return self._normalize_response(payload, top_k)

    def _normalize_response(self, payload: Any, top_k: int) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            items = payload
        elif isinstance(payload, dict):
            items = []
            for key in ("results", "hits", "documents", "items", "data", "docs"):
                value = payload.get(key)
                if isinstance(value, list):
                    items = value
                    break
        else:
            items = []

        normalized: list[dict[str, Any]] = []
        seen = set()

        for item in items:
            if len(normalized) >= top_k:
                break

            if isinstance(item, str):
                text = item.strip()
                if not text or text in seen:
                    continue
                seen.add(text)
                normalized.append({"id": None, "text": text, "source": "external_api", "origin": "api"})
                continue

            if not isinstance(item, dict):
                continue

            text = self._first_non_empty(
                item,
                ("text", "snippet", "content", "body", "summary", "document", "full_text"),
            )
            if not text:
                continue

            text = str(text).strip()
            if not text or text in seen:
                continue

            seen.add(text)
            source = self._first_non_empty(item, ("source", "court", "jurisdiction", "title", "name")) or "external_api"
            normalized.append(
                {
                    "id": item.get("id") or item.get("docid") or item.get("case_id"),
                    "text": text,
                    "source": source,
                    "origin": "api",
                    "metadata": item,
                }
            )

        return normalized

    @staticmethod
    def _first_non_empty(item: dict[str, Any], keys: tuple[str, ...]) -> Any:
        for key in keys:
            value = item.get(key)
            if value not in (None, "", []):
                return value
        return None