"""robots.txt checking."""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx

from tocmancer.core.limits import USER_AGENT


@dataclass(slots=True)
class RobotsDecision:
    allowed: bool
    robots_url: str
    status_code: int | None = None
    error: str | None = None


@dataclass(slots=True)
class RobotsPolicy:
    """A robots.txt policy fetched once and reused for every URL in a crawl."""

    robots_url: str
    parser: RobotFileParser | None = None
    status_code: int | None = None
    error: str | None = None
    deny_all: bool = False
    user_agent: str = field(default=USER_AGENT)

    def allows(self, url: str) -> bool:
        if self.deny_all:
            return False
        if self.parser is None:
            return True
        return self.parser.can_fetch(self.user_agent, url)

    def decision_for(self, url: str) -> RobotsDecision:
        return RobotsDecision(
            allowed=self.allows(url),
            robots_url=self.robots_url,
            status_code=self.status_code,
            error=self.error,
        )


def robots_url_for(url: str) -> str:
    parsed = urlparse(url)
    return urljoin(f"{parsed.scheme}://{parsed.netloc}", "/robots.txt")


def load_robots_policy(url: str, *, timeout: float, user_agent: str = USER_AGENT) -> RobotsPolicy:
    """Fetch robots.txt for the host of ``url`` once and build a reusable policy.

    Follows the conventional interpretation: unreachable or missing robots.txt
    allows crawling, while 401/403 on robots.txt itself denies everything.
    """
    robots_url = robots_url_for(url)
    try:
        response = httpx.get(robots_url, timeout=timeout, headers={"User-Agent": user_agent})
    except httpx.HTTPError as exc:
        return RobotsPolicy(robots_url=robots_url, error=str(exc), user_agent=user_agent)
    if response.status_code in {401, 403}:
        return RobotsPolicy(
            robots_url=robots_url,
            status_code=response.status_code,
            deny_all=True,
            user_agent=user_agent,
        )
    if response.status_code >= 400:
        return RobotsPolicy(
            robots_url=robots_url, status_code=response.status_code, user_agent=user_agent
        )
    return parse_robots_policy(
        response.text,
        robots_url=robots_url,
        status_code=response.status_code,
        user_agent=user_agent,
    )


def parse_robots_policy(
    text: str,
    *,
    robots_url: str = "",
    status_code: int | None = 200,
    user_agent: str = USER_AGENT,
) -> RobotsPolicy:
    """Build a policy from robots.txt text. Useful for offline tests."""
    parser = RobotFileParser()
    parser.set_url(robots_url)
    parser.parse(text.splitlines())
    return RobotsPolicy(
        robots_url=robots_url,
        parser=parser,
        status_code=status_code,
        user_agent=user_agent,
    )


def allowed_by_robots(url: str, *, timeout: float, user_agent: str = USER_AGENT) -> RobotsDecision:
    policy = load_robots_policy(url, timeout=timeout, user_agent=user_agent)
    return policy.decision_for(url)
