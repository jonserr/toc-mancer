"""HTTP fetching with explicit records and conservative defaults."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter

import httpx

from tocmancer.core.limits import USER_AGENT
from tocmancer.core.models import FetchRecord


@dataclass(slots=True)
class FetchResponse:
    url: str
    text: str
    record: FetchRecord
    headers: dict[str, str]


class Fetcher:
    def __init__(self, *, timeout: float, user_agent: str = USER_AGENT) -> None:
        self.client = httpx.Client(
            timeout=timeout,
            follow_redirects=True,
            headers={
                "User-Agent": user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
        )

    def close(self) -> None:
        self.client.close()

    def fetch(self, url: str, *, extra_headers: dict[str, str] | None = None) -> FetchResponse:
        start = perf_counter()
        try:
            response = self.client.get(url, headers=extra_headers)
            elapsed = perf_counter() - start
            record = FetchRecord(
                url=url,
                status_code=response.status_code,
                final_url=str(response.url),
                elapsed_seconds=round(elapsed, 3),
                redirected=str(response.url) != url,
            )
            return FetchResponse(
                url=str(response.url),
                text=response.text,
                record=record,
                headers=dict(response.headers),
            )
        except httpx.TimeoutException as exc:
            return FetchResponse(
                url=url,
                text="",
                record=FetchRecord(url=url, status_code=None, error=f"timeout: {exc}"),
                headers={},
            )
        except httpx.HTTPError as exc:
            return FetchResponse(
                url=url,
                text="",
                record=FetchRecord(url=url, status_code=None, error=str(exc)),
                headers={},
            )

    def __enter__(self) -> Fetcher:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
