"""Lightweight cover-image resolution for selected digest items."""

import asyncio
import logging
import re
from typing import List, Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from .links import http_link
from ..models import ContentItem

logger = logging.getLogger(__name__)

_MAX_HTML_BYTES = 160_000
_CONCURRENCY = 6
_USER_AGENT = "Mozilla/5.0 (compatible; Horizon/2.0.0; +https://github.com/Thysrael/Horizon)"
_GITHUB_RESERVED = frozenset({
    "trending",
    "topics",
    "explore",
    "search",
    "settings",
    "orgs",
    "users",
    "features",
    "marketplace",
    "collections",
    "events",
    "sponsors",
    "notifications",
    "pulls",
    "issues",
    "about",
    "pricing",
    "enterprise",
    "login",
    "join",
})
_SKIP_IMAGE_RE = re.compile(
    r"(favicon|\.ico(\?|$)|\.svg(\?|$)|1x1|spacer|pixel\.gif|badge|avatar)",
    re.IGNORECASE,
)


def github_og_image(url: str) -> Optional[str]:
    """Return GitHub's OpenGraph card URL for repository links."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host not in ("github.com", "www.github.com"):
        return None
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        return None
    owner, repo = parts[0], parts[1]
    if owner.lower() in _GITHUB_RESERVED:
        return None
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not owner or not repo:
        return None
    return f"https://opengraph.githubassets.com/1/{owner}/{repo}"


def _clean_image_url(candidate: Optional[str], base_url: str) -> Optional[str]:
    if not candidate:
        return None
    resolved = urljoin(base_url, candidate.strip())
    safe = http_link(resolved)
    if not safe:
        return None
    if _SKIP_IMAGE_RE.search(safe):
        return None
    return safe


def _extract_meta_image(html: str, base_url: str) -> Optional[str]:
    soup = BeautifulSoup(html, "html.parser")
    selectors = (
        ("meta", {"property": "og:image"}),
        ("meta", {"property": "og:image:secure_url"}),
        ("meta", {"name": "twitter:image"}),
        ("meta", {"property": "twitter:image"}),
    )
    for tag_name, attrs in selectors:
        tag = soup.find(tag_name, attrs=attrs)
        if tag and tag.get("content"):
            url = _clean_image_url(str(tag["content"]), base_url)
            if url:
                return url
    return None


async def _fetch_og_image(
    url: str,
    http_client: httpx.AsyncClient,
    *,
    timeout: float,
) -> Optional[str]:
    headers = {
        "User-Agent": _USER_AGENT,
        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.1",
    }
    try:
        async with http_client.stream(
            "GET",
            url,
            headers=headers,
            follow_redirects=True,
            timeout=timeout,
        ) as resp:
            if resp.status_code >= 400:
                return None
            content_type = resp.headers.get("content-type", "").lower()
            if "html" not in content_type:
                return None
            buf = bytearray()
            async for chunk in resp.aiter_bytes():
                buf.extend(chunk)
                if len(buf) >= _MAX_HTML_BYTES or b"</head>" in bytes(buf).lower():
                    break
            html = bytes(buf).decode(resp.encoding or "utf-8", errors="ignore")
            return _extract_meta_image(html, str(resp.url))
    except Exception as exc:
        logger.debug("Cover image fetch skipped for %s: %s", url, exc)
        return None


async def resolve_item_images(
    items: List[ContentItem],
    http_client: httpx.AsyncClient,
    *,
    timeout: float = 6.0,
) -> int:
    """Populate metadata['image_url'] for selected items on a best-effort basis."""
    sem = asyncio.Semaphore(_CONCURRENCY)

    async def resolve_one(item: ContentItem) -> bool:
        existing = item.metadata.get("image_url")
        if existing and http_link(existing):
            return True

        url = str(item.url)
        gh_card = github_og_image(url)
        if gh_card:
            item.metadata["image_url"] = gh_card
            return True

        async with sem:
            og = await _fetch_og_image(url, http_client, timeout=timeout)
        if og:
            item.metadata["image_url"] = og
            return True
        return False

    results = await asyncio.gather(*(resolve_one(item) for item in items), return_exceptions=True)
    return sum(1 for r in results if r is True)
