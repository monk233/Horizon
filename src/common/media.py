"""Lightweight multi-image cover/gallery resolution for selected digest items."""

import asyncio
import logging
import re
from typing import Iterable, List, Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from .links import http_link
from ..models import ContentItem

logger = logging.getLogger(__name__)

_MAX_HTML_BYTES = 350_000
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
    r"(shields\.io|trendshift\.io|hellogithub\.com|star-history|badgen\.net|"
    r"contrib\.rocks|badge|avatar|avatars\.githubusercontent|gravatar|emoji|favicon|"
    r"\.ico(\?|$)|\.svg(\?|$)|1x1|spacer|pixel\.gif|doubleclick|tracking|"
    r"button|sponsor|donate|ko-fi|buymeacoffee|patreon|contributors\.svg|"
    r"opencollective\.com|komarev\.com|github-readme-stats|streak-stats|"
    r"vercel\.app/api|wechat|weixin|qrcode|qr[-_./]|group[-_.]qr|logomark|"
    r"[-_/]?logo([-_.]|\.(?:png|jpe?g|webp))(\?|$))",
    re.IGNORECASE,
)


def github_repo_parts(url: str) -> Optional[tuple[str, str]]:
    """Return (owner, repo) when url points to a GitHub repository."""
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
    return owner, repo


def github_og_image(url: str) -> Optional[str]:
    """Return GitHub's OpenGraph card URL for repository links."""
    parts = github_repo_parts(url)
    if not parts:
        return None
    owner, repo = parts
    return f"https://opengraph.githubassets.com/1/{owner}/{repo}"


def _decode_camo_url(url: str) -> Optional[str]:
    parsed = urlparse(url)
    if (parsed.hostname or "").lower() != "camo.githubusercontent.com":
        return None
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        return None
    hex_part = parts[1]
    if len(hex_part) % 2 != 0:
        return None
    try:
        decoded = bytes.fromhex(hex_part).decode("utf-8", errors="ignore")
    except ValueError:
        return None
    return decoded if decoded.startswith(("http://", "https://")) else None


def _clean_image_url(candidate: Optional[str], base_url: str) -> Optional[str]:
    if not candidate:
        return None
    raw = candidate.strip()
    if not raw or raw.startswith("data:"):
        return None
    resolved = urljoin(base_url, raw)
    safe = http_link(resolved)
    if not safe:
        return None
    if _SKIP_IMAGE_RE.search(safe):
        return None
    decoded_camo = _decode_camo_url(safe)
    if decoded_camo and _SKIP_IMAGE_RE.search(decoded_camo):
        return None
    return safe


def _is_too_small(img_tag) -> bool:
    for attr, minimum in (("width", 180), ("height", 100)):
        val = img_tag.get(attr)
        if not val:
            continue
        m = re.match(r"^\s*(\d+)", str(val))
        if m and int(m.group(1)) < minimum:
            return True
    return False


def _canonical_image_key(url: str) -> str:
    """Collapse resize/format/thumbnail variants of the same image."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = parsed.path

    # Google CDN resize params like =w528-h297-n-nu-rw-lo vs =w1200-h630-n-nu-rw
    if host.endswith(("googleusercontent.com", "ggpht.com")):
        path = re.sub(r"=w\d+.*$", "", path)
        return f"{host}{path}"

    # Hugo processed variants like hero_hu_d742049834cbf8a0.jpg vs hero_hu_b2195226353ee6f4.webp
    path = re.sub(r"_hu_[0-9a-f]+\.[a-z0-9]+$", "_hu", path, flags=re.IGNORECASE)

    # Thumbnail prefix like /t-nvidia-euv-capacity-share.png vs /nvidia-euv-capacity-share.png
    slash = path.rfind("/")
    dirname = path[: slash + 1] if slash >= 0 else ""
    basename = path[slash + 1 :] if slash >= 0 else path
    if basename.startswith("t-") and len(basename) > 4:
        basename = basename[2:]
    return f"{host}{dirname}{basename}"


def _image_quality_score(url: str) -> tuple[int, int, int]:
    """Prefer higher-resolution, non-thumbnail, lossless/standard image variants."""
    parsed = urlparse(url)
    w_match = re.search(r"=w(\d+)", parsed.path)
    width_hint = int(w_match.group(1)) if w_match else 0

    basename = parsed.path.rsplit("/", 1)[-1]
    not_thumb = 0 if basename.startswith("t-") else 1
    not_low = 0 if parsed.path.endswith("-lo") else 1
    fmt_pref = 2 if re.search(r"\.(png|jpe?g)(\?|$)", url, re.IGNORECASE) else (1 if re.search(r"\.webp(\?|$)", url, re.IGNORECASE) else 0)
    return (width_hint, not_thumb + not_low, fmt_pref)


def _merge_urls(existing: Iterable[str], candidates: Iterable[str], *, limit: int = 5) -> List[str]:
    best_by_key: dict[str, tuple[str, tuple[int, int, int]]] = {}
    order: List[str] = []
    for raw in (*existing, *candidates):
        safe = _clean_image_url(raw, "")
        if not safe:
            continue
        key = _canonical_image_key(safe)
        score = _image_quality_score(safe)
        if key not in best_by_key:
            best_by_key[key] = (safe, score)
            order.append(key)
        elif score > best_by_key[key][1]:
            best_by_key[key] = (safe, score)
    return [best_by_key[k][0] for k in order[:limit]]


def _extract_meta_images(soup: BeautifulSoup, base_url: str) -> List[str]:
    out: List[str] = []
    selectors = (
        ("meta", {"property": "og:image"}),
        ("meta", {"property": "og:image:secure_url"}),
        ("meta", {"name": "twitter:image"}),
        ("meta", {"property": "twitter:image"}),
    )
    for tag_name, attrs in selectors:
        for tag in soup.find_all(tag_name, attrs=attrs):
            url = _clean_image_url(tag.get("content"), base_url)
            if url:
                out.append(url)
    return out


def _is_badge_link(img_tag) -> bool:
    parent_a = img_tag.find_parent("a")
    if not parent_a:
        return False
    href = str(parent_a.get("href") or "")
    if re.search(r"(shields\.io|trendshift\.io|hellogithub\.com|/actions|/workflows|star-history|codecov\.io|coveralls\.io)", href, re.IGNORECASE):
        return True
    return False


def _extract_content_images(
    html: str,
    base_url: str,
    *,
    github_readme: bool = False,
    limit: int = 5,
) -> List[str]:
    soup = BeautifulSoup(html, "html.parser")
    candidates: List[str] = []

    if github_readme:
        container = soup.select_one("article.markdown-body")
        if not container:
            return []
        for img in container.find_all("img"):
            if _is_too_small(img) or _is_badge_link(img):
                continue
            canonical = str(img.get("data-canonical-src") or "")
            if canonical and _SKIP_IMAGE_RE.search(canonical):
                continue
            src = img.get("src") or canonical
            if not src:
                continue
            # Prefer real repository screenshots over proxied external badges
            if "camo.githubusercontent.com" in str(src):
                decoded = _decode_camo_url(str(src)) or canonical
                if not decoded or _SKIP_IMAGE_RE.search(decoded):
                    continue
                if "style=flat" in decoded or "style=for-the-badge" in decoded or "logo=" in decoded:
                    continue
            alt = str(img.get("alt") or "")
            if re.search(r"(license|stars|version|build|ci|badge|pr|commits|qq|sponsor|logo)", alt, re.IGNORECASE):
                continue
            url = _clean_image_url(src, base_url)
            if url:
                candidates.append(url)
        return _merge_urls((), candidates, limit=limit)

    candidates.extend(_extract_meta_images(soup, base_url))

    container = soup.find("article") or soup.find("main") or soup.find("body")
    if container:
        for chrome in container.select("header, footer, nav, aside"):
            chrome.decompose()
        for img in container.find_all("img"):
            if _is_too_small(img) or _is_badge_link(img):
                continue
            src = img.get("src") or img.get("data-src")
            url = _clean_image_url(src, base_url)
            if url:
                candidates.append(url)

    return _merge_urls((), candidates, limit=limit)


async def _fetch_page_images(
    url: str,
    http_client: httpx.AsyncClient,
    *,
    timeout: float,
    github_readme: bool = False,
    limit: int = 5,
) -> List[str]:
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
                return []
            content_type = resp.headers.get("content-type", "").lower()
            if "html" not in content_type:
                return []
            buf = bytearray()
            async for chunk in resp.aiter_bytes():
                buf.extend(chunk)
                if len(buf) >= _MAX_HTML_BYTES:
                    break
            html = bytes(buf).decode(resp.encoding or "utf-8", errors="ignore")
            return _extract_content_images(
                html,
                str(resp.url),
                github_readme=github_readme,
                limit=limit,
            )
    except Exception as exc:
        logger.debug("Cover image fetch skipped for %s: %s", url, exc)
        return []


async def resolve_item_images(
    items: List[ContentItem],
    http_client: httpx.AsyncClient,
    *,
    timeout: float = 6.0,
    max_images: int = 5,
) -> int:
    """Populate metadata['image_urls'] (up to max_images) and metadata['image_url']."""
    sem = asyncio.Semaphore(_CONCURRENCY)

    async def resolve_one(item: ContentItem) -> int:
        existing_raw = item.metadata.get("image_urls")
        existing: List[str] = []
        if isinstance(existing_raw, list):
            existing.extend(str(u) for u in existing_raw if u)
        if item.metadata.get("image_url"):
            existing.insert(0, str(item.metadata["image_url"]))

        urls = _merge_urls((), existing, limit=max_images)
        url = str(item.url)
        gh_parts = github_repo_parts(url)

        if gh_parts:
            owner, repo = gh_parts
            og_card = f"https://opengraph.githubassets.com/1/{owner}/{repo}"
            urls = _merge_urls([og_card], urls, limit=max_images)
            if len(urls) < max_images:
                repo_url = f"https://github.com/{owner}/{repo}"
                async with sem:
                    readme_imgs = await _fetch_page_images(
                        repo_url,
                        http_client,
                        timeout=timeout,
                        github_readme=True,
                        limit=max_images,
                    )
                urls = _merge_urls(urls, readme_imgs, limit=max_images)
        elif len(urls) < max_images:
            async with sem:
                page_imgs = await _fetch_page_images(
                    url,
                    http_client,
                    timeout=timeout,
                    github_readme=False,
                    limit=max_images,
                )
            urls = _merge_urls(urls, page_imgs, limit=max_images)

        if urls:
            item.metadata["image_urls"] = urls
            item.metadata["image_url"] = urls[0]
        return len(urls)

    results = await asyncio.gather(*(resolve_one(item) for item in items), return_exceptions=True)
    return sum(1 for r in results if isinstance(r, int) and r > 0)
