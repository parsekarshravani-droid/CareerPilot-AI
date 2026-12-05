"""Job import: pasted descriptions, safe URL fetching, permitted providers.

No scraping of sites that forbid it. URL import fetches a single public page
the user explicitly provides, with SSRF protections. Provider imports use the
Adzuna API when credentials are configured.
"""

from __future__ import annotations

import ipaddress
import re
import socket
from html.parser import HTMLParser
from urllib.parse import urlparse

from flask import current_app

from ..utils.errors import ApiError

MAX_PAGE_BYTES = 1_500_000
USER_AGENT = "CareerPilotAI/1.0 (job description importer)"
BLOCKED_HOSTNAMES = {"localhost", "metadata.google.internal"}


class _TextExtractor(HTMLParser):
    """Strip markup and script/style content from a job page."""

    SKIP_TAGS = {"script", "style", "noscript", "svg", "nav", "footer", "header"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
        elif tag in {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr"}:
            self._chunks.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data):
        if not self._skip_depth:
            self._chunks.append(data)

    def text(self) -> str:
        joined = "".join(self._chunks)
        joined = re.sub(r"[ \t]+", " ", joined)
        joined = re.sub(r"\n\s*\n+", "\n", joined)
        return joined.strip()


def _is_public_host(hostname: str) -> bool:
    if not hostname or hostname.lower() in BLOCKED_HOSTNAMES:
        return False
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        return False
    for info in infos:
        address = info[4][0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return False
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            return False
    return True


def validate_public_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise ApiError("Only http(s) job URLs can be imported", 400)
    if not parsed.hostname or not _is_public_host(parsed.hostname):
        raise ApiError("That URL cannot be fetched", 400)
    return url.strip()


def fetch_job_url(url: str) -> dict:
    """Fetch one public job posting and return cleaned text + parsed labels."""
    import requests

    safe_url = validate_public_url(url)
    try:
        response = requests.get(
            safe_url,
            timeout=10,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
            stream=True,
        )
    except requests.RequestException as exc:
        raise ApiError("Could not reach that job URL", 400) from exc

    with response:
        if response.status_code >= 400:
            raise ApiError(f"Job page returned HTTP {response.status_code}", 400)
        content_type = response.headers.get("Content-Type", "")
        if "html" not in content_type and "text/plain" not in content_type:
            raise ApiError("That URL is not an HTML job posting", 415)
        raw = response.raw.read(MAX_PAGE_BYTES + 1, decode_content=True)
        if len(raw) > MAX_PAGE_BYTES:
            raise ApiError("Job page is too large to import", 413)

    encoding = response.encoding or "utf-8"
    html = raw.decode(encoding, errors="replace")
    parser = _TextExtractor()
    parser.feed(html)
    text = parser.text()[:20_000]
    if len(text) < 80:
        raise ApiError("Could not extract readable text from that page", 422)

    from .match_calculator import parse_job_description

    labels = parse_job_description(text)
    return {
        "url": safe_url,
        "description": text,
        "title": labels["title"][:200],
        "company": labels["company"][:200],
        "location": labels["location"][:160],
        "job_type": labels["job_type"],
        "source": "url",
        "notice": "Imported text is user-supplied content; verify details on the original posting.",
    }


def search_permitted_jobs(query: str, location: str = "", limit: int = 10) -> dict:
    """Search via the Adzuna API when configured (permitted, licensed data)."""
    app_id = current_app.config.get("ADZUNA_APP_ID")
    app_key = current_app.config.get("ADZUNA_APP_KEY")
    if not app_id or not app_key:
        return {
            "provider": "none",
            "jobs": [],
            "notice": (
                "Live job search is not configured. Add ADZUNA_APP_ID/ADZUNA_APP_KEY "
                "in the backend environment, or paste a job description / URL manually."
            ),
        }

    import requests

    country = current_app.config.get("ADZUNA_COUNTRY", "in")
    params = {
        "app_id": app_id,
        "app_key": app_key,
        "results_per_page": min(max(limit, 1), 20),
        "what": query,
        "content-type": "application/json",
    }
    if location:
        params["where"] = location

    try:
        response = requests.get(
            f"https://api.adzuna.com/v1/api/jobs/{country}/search/1",
            params=params,
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:
        raise ApiError("Job provider request failed", 502) from exc

    jobs = []
    for item in payload.get("results", [])[:limit]:
        jobs.append(
            {
                "title": item.get("title", "")[:200],
                "company": (item.get("company") or {}).get("display_name", "")[:200],
                "location": (item.get("location") or {}).get("display_name", "")[:160],
                "description": (item.get("description") or "")[:20_000],
                "url": item.get("redirect_url", ""),
                "source": "adzuna",
                "salary_range": _salary(item),
            }
        )
    return {"provider": "adzuna", "jobs": jobs, "notice": "Results provided by Adzuna."}


def _salary(item: dict) -> str:
    low, high = item.get("salary_min"), item.get("salary_max")
    if low and high:
        return f"{int(low):,} - {int(high):,}"
    return ""
