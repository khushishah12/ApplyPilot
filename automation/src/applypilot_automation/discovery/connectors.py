"""Modular job source connectors for official APIs, public feeds, career pages, and mocks."""

from datetime import UTC, datetime
import json
from typing import Any, Protocol
from urllib.parse import urljoin

from bs4 import BeautifulSoup
import defusedxml.ElementTree as ET
import httpx

from applypilot_automation.discovery.robots_and_http import polite_get
from applypilot_automation.discovery.types import (
    ConnectorFetchResult,
    PermanentSourceError,
    RawJobListing,
    TemporarySourceError,
)


class BaseJobConnector(Protocol):
    """Protocol implemented by every ApplyPilot job discovery source connector."""

    platform: str

    def fetch_listings(
        self,
        *,
        base_url: str,
        board_identifier: str | None,
        config: dict[str, Any],
        respect_robots_txt: bool,
        rate_limit_rpm: int,
        etag: str | None,
        last_modified: str | None,
        previous_content_hash: str | None,
        user_agent: str,
        timeout: float = 15.0,
        http_client: httpx.Client | None = None,
    ) -> ConnectorFetchResult: ...


def _first_element(parent: Any, *tags: str) -> Any:
    for tag in tags:
        el = parent.find(tag)
        if el is not None:
            return el
    return None


def _parse_iso_or_epoch(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        # Lever timestamps are milliseconds since epoch
        ts = value / 1000.0 if value > 10_000_000_000 else float(value)
        return datetime.fromtimestamp(ts, tz=UTC)
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        try:
            if cleaned.endswith("Z"):
                cleaned = cleaned[:-1] + "+00:00"
            dt = datetime.fromisoformat(cleaned)
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        except ValueError:
            return None
    return None


class GreenhouseConnector:
    """Connector for official public Greenhouse Job Board API."""

    platform = "greenhouse"

    def fetch_listings(
        self,
        *,
        base_url: str,
        board_identifier: str | None,
        config: dict[str, Any],
        respect_robots_txt: bool,
        rate_limit_rpm: int,
        etag: str | None,
        last_modified: str | None,
        previous_content_hash: str | None,
        user_agent: str,
        timeout: float = 15.0,
        http_client: httpx.Client | None = None,
    ) -> ConnectorFetchResult:
        token = (board_identifier or config.get("board_token") or "").strip()
        api_url = (
            f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
            if token and "boards-api.greenhouse.io" not in base_url
            else base_url
        )

        resp = polite_get(
            api_url,
            user_agent=user_agent,
            rate_limit_key=f"greenhouse:{token or base_url}",
            rate_limit_rpm=rate_limit_rpm,
            respect_robots=respect_robots_txt,
            etag=etag,
            last_modified=last_modified,
            timeout=timeout,
            client=http_client,
        )
        if resp.not_modified or (previous_content_hash and resp.content_hash == previous_content_hash):
            return ConnectorFetchResult(
                listings=[],
                unchanged=True,
                etag=resp.etag,
                last_modified=resp.last_modified,
                content_hash=resp.content_hash or previous_content_hash,
            )

        data = json.loads(resp.text)
        company_name = str(config.get("company_name") or token or "Greenhouse Employer").strip()
        listings: list[RawJobListing] = []
        for item in data.get("jobs", []):
            job_id = str(item.get("id", "")).strip()
            url = str(item.get("absolute_url") or "").strip()
            if not job_id or not url:
                continue
            loc = (item.get("location") or {}).get("name")
            depts = [d.get("name") for d in item.get("departments", []) if d.get("name")]
            listings.append(
                RawJobListing(
                    source_identifier=job_id,
                    source_platform=self.platform,
                    title=str(item.get("title") or "Untitled Role").strip(),
                    company_name=company_name,
                    description_raw=str(item.get("content") or ""),
                    original_job_url=url,
                    direct_apply_url=f"{url}#app",
                    location=loc,
                    posting_date=_parse_iso_or_epoch(item.get("updated_at") or item.get("first_published")),
                    departments=depts,
                )
            )
        return ConnectorFetchResult(
            listings=listings,
            unchanged=False,
            etag=resp.etag,
            last_modified=resp.last_modified,
            content_hash=resp.content_hash,
        )


class LeverConnector:
    """Connector for official public Lever Postings API."""

    platform = "lever"

    def fetch_listings(
        self,
        *,
        base_url: str,
        board_identifier: str | None,
        config: dict[str, Any],
        respect_robots_txt: bool,
        rate_limit_rpm: int,
        etag: str | None,
        last_modified: str | None,
        previous_content_hash: str | None,
        user_agent: str,
        timeout: float = 15.0,
        http_client: httpx.Client | None = None,
    ) -> ConnectorFetchResult:
        site = (board_identifier or config.get("site") or "").strip()
        api_url = (
            f"https://api.lever.co/v0/postings/{site}?mode=json"
            if site and "api.lever.co" not in base_url
            else base_url
        )

        resp = polite_get(
            api_url,
            user_agent=user_agent,
            rate_limit_key=f"lever:{site or base_url}",
            rate_limit_rpm=rate_limit_rpm,
            respect_robots=respect_robots_txt,
            etag=etag,
            last_modified=last_modified,
            timeout=timeout,
            client=http_client,
        )
        if resp.not_modified or (previous_content_hash and resp.content_hash == previous_content_hash):
            return ConnectorFetchResult(
                listings=[],
                unchanged=True,
                etag=resp.etag,
                last_modified=resp.last_modified,
                content_hash=resp.content_hash or previous_content_hash,
            )

        data = json.loads(resp.text)
        if not isinstance(data, list):
            raise PermanentSourceError("Unexpected Lever API payload shape.")

        company_name = str(config.get("company_name") or site or "Lever Employer").strip()
        listings: list[RawJobListing] = []
        for item in data:
            job_id = str(item.get("id", "")).strip()
            hosted_url = str(item.get("hostedUrl") or "").strip()
            if not job_id or not hosted_url:
                continue
            cats = item.get("categories") or {}
            description = str(item.get("descriptionPlain") or item.get("description") or "")
            lists_text = "\n".join(
                f"{blk.get('text', '')}: {blk.get('content', '')}"
                for blk in item.get("lists", [])
                if isinstance(blk, dict)
            )
            listings.append(
                RawJobListing(
                    source_identifier=job_id,
                    source_platform=self.platform,
                    title=str(item.get("text") or "Untitled Role").strip(),
                    company_name=company_name,
                    description_raw=f"{description}\n{lists_text}".strip(),
                    original_job_url=hosted_url,
                    direct_apply_url=str(item.get("applyUrl") or f"{hosted_url}/apply"),
                    location=cats.get("location"),
                    work_mode_hint=item.get("workplaceType"),
                    employment_type_hint=cats.get("commitment"),
                    posting_date=_parse_iso_or_epoch(item.get("createdAt")),
                    departments=[cats["team"]] if cats.get("team") else [],
                )
            )
        return ConnectorFetchResult(
            listings=listings,
            unchanged=False,
            etag=resp.etag,
            last_modified=resp.last_modified,
            content_hash=resp.content_hash,
        )


class PublicJobApiConnector:
    """Connector for documented public JSON job APIs (e.g., Remotive, Arbeitnow)."""

    platform = "public_api"

    def fetch_listings(
        self,
        *,
        base_url: str,
        board_identifier: str | None,
        config: dict[str, Any],
        respect_robots_txt: bool,
        rate_limit_rpm: int,
        etag: str | None,
        last_modified: str | None,
        previous_content_hash: str | None,
        user_agent: str,
        timeout: float = 15.0,
        http_client: httpx.Client | None = None,
    ) -> ConnectorFetchResult:
        resp = polite_get(
            base_url,
            user_agent=user_agent,
            rate_limit_key=f"public_api:{base_url}",
            rate_limit_rpm=rate_limit_rpm,
            respect_robots=respect_robots_txt,
            etag=etag,
            last_modified=last_modified,
            timeout=timeout,
            client=http_client,
        )
        if resp.not_modified or (previous_content_hash and resp.content_hash == previous_content_hash):
            return ConnectorFetchResult(
                listings=[],
                unchanged=True,
                etag=resp.etag,
                last_modified=resp.last_modified,
                content_hash=resp.content_hash or previous_content_hash,
            )

        payload = json.loads(resp.text)
        rows = payload.get("jobs") or payload.get("data") or (payload if isinstance(payload, list) else [])
        listings: list[RawJobListing] = []
        for item in rows:
            if not isinstance(item, dict):
                continue
            ext_id = str(item.get("id") or item.get("slug") or item.get("url") or "").strip()
            job_url = str(item.get("url") or item.get("application_url") or "").strip()
            if not ext_id or not job_url:
                continue
            listings.append(
                RawJobListing(
                    source_identifier=ext_id,
                    source_platform=str(config.get("provider_name") or self.platform),
                    title=str(item.get("title") or "Untitled Role").strip(),
                    company_name=str(item.get("company_name") or item.get("company") or "Employer").strip(),
                    description_raw=str(item.get("description") or ""),
                    original_job_url=job_url,
                    direct_apply_url=str(item.get("application_url") or job_url),
                    location=item.get("candidate_required_location") or item.get("location"),
                    work_mode_hint="remote" if item.get("remote") is True else None,
                    employment_type_hint=item.get("job_type") or (
                        ",".join(item.get("job_types", [])) if isinstance(item.get("job_types"), list) else None
                    ),
                    posting_date=_parse_iso_or_epoch(item.get("publication_date") or item.get("created_at")),
                    tags=[str(t) for t in (item.get("tags") or []) if t],
                )
            )
        return ConnectorFetchResult(
            listings=listings,
            unchanged=False,
            etag=resp.etag,
            last_modified=resp.last_modified,
            content_hash=resp.content_hash,
        )


class PublicFeedConnector:
    """Connector for public RSS/Atom job feeds using defusedxml."""

    platform = "rss_feed"

    def fetch_listings(
        self,
        *,
        base_url: str,
        board_identifier: str | None,
        config: dict[str, Any],
        respect_robots_txt: bool,
        rate_limit_rpm: int,
        etag: str | None,
        last_modified: str | None,
        previous_content_hash: str | None,
        user_agent: str,
        timeout: float = 15.0,
        http_client: httpx.Client | None = None,
    ) -> ConnectorFetchResult:
        resp = polite_get(
            base_url,
            user_agent=user_agent,
            rate_limit_key=f"rss_feed:{base_url}",
            rate_limit_rpm=rate_limit_rpm,
            respect_robots=respect_robots_txt,
            etag=etag,
            last_modified=last_modified,
            timeout=timeout,
            client=http_client,
        )
        if resp.not_modified or (previous_content_hash and resp.content_hash == previous_content_hash):
            return ConnectorFetchResult(
                listings=[],
                unchanged=True,
                etag=resp.etag,
                last_modified=resp.last_modified,
                content_hash=resp.content_hash or previous_content_hash,
            )

        root = ET.fromstring(resp.text)
        default_company = str(config.get("company_name") or board_identifier or "Feed Employer")
        listings: list[RawJobListing] = []
        items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
        for item in items:
            title_el = _first_element(item, "title", "{http://www.w3.org/2005/Atom}title")
            link_el = _first_element(item, "link", "{http://www.w3.org/2005/Atom}link")
            guid_el = _first_element(item, "guid", "{http://www.w3.org/2005/Atom}id")
            desc_el = _first_element(
                item,
                "description",
                "{http://www.w3.org/2005/Atom}summary",
                "{http://www.w3.org/2005/Atom}content",
            )
            pub_el = _first_element(item, "pubDate", "{http://www.w3.org/2005/Atom}updated")

            link = ""
            if link_el is not None:
                link = (link_el.attrib.get("href") or link_el.text or "").strip()
            ext_id = ((guid_el.text if guid_el is not None else None) or link).strip()
            if not ext_id or not link:
                continue

            listings.append(
                RawJobListing(
                    source_identifier=ext_id,
                    source_platform=self.platform,
                    title=(title_el.text if title_el is not None and title_el.text else "Untitled Role").strip(),
                    company_name=default_company,
                    description_raw=(desc_el.text if desc_el is not None and desc_el.text else ""),
                    original_job_url=link,
                    direct_apply_url=link,
                    posting_date=_parse_iso_or_epoch(pub_el.text if pub_el is not None else None),
                )
            )
        return ConnectorFetchResult(
            listings=listings,
            unchanged=False,
            etag=resp.etag,
            last_modified=resp.last_modified,
            content_hash=resp.content_hash,
        )


class CareerPageConnector:
    """Connector for robots.txt-permitted official career pages publishing schema.org JobPosting JSON-LD."""

    platform = "career_page"

    def fetch_listings(
        self,
        *,
        base_url: str,
        board_identifier: str | None,
        config: dict[str, Any],
        respect_robots_txt: bool,
        rate_limit_rpm: int,
        etag: str | None,
        last_modified: str | None,
        previous_content_hash: str | None,
        user_agent: str,
        timeout: float = 15.0,
        http_client: httpx.Client | None = None,
    ) -> ConnectorFetchResult:
        resp = polite_get(
            base_url,
            user_agent=user_agent,
            rate_limit_key=f"career_page:{base_url}",
            rate_limit_rpm=rate_limit_rpm,
            respect_robots=respect_robots_txt,
            etag=etag,
            last_modified=last_modified,
            timeout=timeout,
            client=http_client,
        )
        if resp.not_modified or (previous_content_hash and resp.content_hash == previous_content_hash):
            return ConnectorFetchResult(
                listings=[],
                unchanged=True,
                etag=resp.etag,
                last_modified=resp.last_modified,
                content_hash=resp.content_hash or previous_content_hash,
            )

        soup = BeautifulSoup(resp.text, "html.parser")
        default_company = str(config.get("company_name") or board_identifier or "Company Careers")
        listings: list[RawJobListing] = []

        for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
            try:
                loaded = json.loads(script.string or "{}")
            except json.JSONDecodeError:
                continue
            nodes = loaded if isinstance(loaded, list) else [loaded]
            for node in nodes:
                if not isinstance(node, dict) or node.get("@type") != "JobPosting":
                    continue
                job_url = urljoin(base_url, str(node.get("url") or base_url))
                ext_id = str(
                    (node.get("identifier") or {}).get("value")
                    if isinstance(node.get("identifier"), dict)
                    else node.get("identifier") or job_url
                )
                org = node.get("hiringOrganization") or {}
                company = str(org.get("name") if isinstance(org, dict) else default_company) or default_company
                loc_obj = node.get("jobLocation") or {}
                addr = loc_obj.get("address") if isinstance(loc_obj, dict) else {}
                location = None
                if isinstance(addr, dict):
                    location = ", ".join(
                        p for p in [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")] if p
                    ) or None
                listings.append(
                    RawJobListing(
                        source_identifier=ext_id,
                        source_platform=self.platform,
                        title=str(node.get("title") or "Untitled Role").strip(),
                        company_name=company,
                        description_raw=str(node.get("description") or ""),
                        original_job_url=job_url,
                        direct_apply_url=job_url,
                        location=location,
                        work_mode_hint="remote" if node.get("jobLocationType") == "TELECOMMUTE" else None,
                        employment_type_hint=str(node.get("employmentType") or "") or None,
                        posting_date=_parse_iso_or_epoch(node.get("datePosted")),
                        deadline=_parse_iso_or_epoch(node.get("validThrough")),
                    )
                )

        return ConnectorFetchResult(
            listings=listings,
            unchanged=False,
            etag=resp.etag,
            last_modified=resp.last_modified,
            content_hash=resp.content_hash,
        )


class MockJobConnector:
    """Deterministic in-memory connector for testing discovery, updates, failures, and expiry."""

    platform = "mock"

    def fetch_listings(
        self,
        *,
        base_url: str,
        board_identifier: str | None,
        config: dict[str, Any],
        respect_robots_txt: bool,
        rate_limit_rpm: int,
        etag: str | None,
        last_modified: str | None,
        previous_content_hash: str | None,
        user_agent: str,
        timeout: float = 15.0,
        http_client: httpx.Client | None = None,
    ) -> ConnectorFetchResult:
        if config.get("simulate_temporary_failure"):
            raise TemporarySourceError("Simulated temporary 503 source outage.")
        if config.get("simulate_unchanged"):
            return ConnectorFetchResult(
                listings=[],
                unchanged=True,
                etag=etag,
                last_modified=last_modified,
                content_hash=previous_content_hash,
            )

        listings: list[RawJobListing] = []
        for raw in config.get("listings", []):
            listings.append(
                RawJobListing(
                    source_identifier=str(raw["source_identifier"]),
                    source_platform=str(raw.get("source_platform") or self.platform),
                    title=str(raw["title"]),
                    company_name=str(raw["company_name"]),
                    description_raw=str(raw.get("description_raw", "")),
                    original_job_url=str(raw["original_job_url"]),
                    direct_apply_url=raw.get("direct_apply_url"),
                    location=raw.get("location"),
                    work_mode_hint=raw.get("work_mode_hint"),
                    employment_type_hint=raw.get("employment_type_hint"),
                    posting_date=_parse_iso_or_epoch(raw.get("posting_date")),
                    deadline=_parse_iso_or_epoch(raw.get("deadline")),
                    compensation_min=raw.get("compensation_min"),
                    compensation_max=raw.get("compensation_max"),
                    compensation_currency=raw.get("compensation_currency"),
                    compensation_period=raw.get("compensation_period"),
                )
            )
        return ConnectorFetchResult(
            listings=listings,
            unchanged=False,
            content_hash=config.get("content_hash"),
        )


_CONNECTORS: dict[str, BaseJobConnector] = {
    "greenhouse": GreenhouseConnector(),
    "lever": LeverConnector(),
    "public_api": PublicJobApiConnector(),
    "rss_feed": PublicFeedConnector(),
    "career_page": CareerPageConnector(),
    "mock": MockJobConnector(),
}


def get_connector_for_platform(platform: str) -> BaseJobConnector:
    """Resolve modular connector instance by source platform name."""
    key = platform.strip().lower()
    if key not in _CONNECTORS:
        raise PermanentSourceError(f"Unsupported job discovery platform: '{platform}'.")
    return _CONNECTORS[key]
