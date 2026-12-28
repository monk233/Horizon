#!/usr/bin/env python3
"""Fetch dynamic interests and sources from a secret GitHub Gist and merge into config.json.

Fail-safe by design: if HORIZON_GIST_URL is unset, unreachable, returns invalid JSON,
or produces a configuration that fails Horizon schema/profile validation, this script
logs a warning (without ever printing the secret Gist URL) and exits 0 leaving the
base config untouched.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.models import Config
from src.processing.profiles import ProfileRegistry

ALL_5_PROFILES = [
    "dev-ecosystem",
    "tech-insights",
    "industry-news",
    "rumors-previews",
    "other-news",
]


def _append_cache_buster(url: str) -> str:
    parsed = urlparse(url)
    query_items = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k != "_ts"]
    query_items.append(("_ts", str(int(time.time()))))
    return urlunparse(parsed._replace(query=urlencode(query_items)))


def _clean_str_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        if isinstance(item, str):
            cleaned = item.strip()
            if cleaned:
                result.append(cleaned)
    return result


def _is_positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _norm_url(url: str) -> str:
    return url.strip().rstrip("/").lower()


def _host_name(url: str) -> str:
    parsed = urlparse(url)
    host = (parsed.hostname or "").strip()
    if host.startswith("www."):
        host = host[4:]
    return host or url.strip()


def _build_focus_section(interest_focus: list[str], ignore_topics: list[str]) -> str:
    lines = ["", "", "## Dynamic Personal Focus", ""]
    if interest_focus:
        lines.append("Prioritize these topics and boost their relevance score by +1 to +2 (capped at 10):")
        for topic in interest_focus:
            lines.append(f"- {topic}")
        lines.append("")
    if ignore_topics:
        lines.append("De-prioritize or down-rank these topics unless there is a major breakthrough:")
        for topic in ignore_topics:
            lines.append(f"- {topic}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _apply_runtime_profiles(
    config: dict[str, Any],
    runtime_profiles_dir: str,
    interest_focus: list[str],
    ignore_topics: list[str],
) -> int:
    processing = config.setdefault("processing", {})
    base_dir_str = processing.get("profiles_dir", "profiles")
    base_dir = Path(base_dir_str).expanduser()
    if not base_dir.is_absolute():
        base_dir = (REPO_ROOT / base_dir).resolve()

    target_dir = Path(runtime_profiles_dir).expanduser()
    resolved_target = target_dir.resolve() if target_dir.is_absolute() else (REPO_ROOT / target_dir).resolve()

    if not base_dir.is_dir():
        raise FileNotFoundError(f"Base profiles directory not found: {base_dir}")

    if resolved_target.exists():
        shutil.rmtree(resolved_target)
    shutil.copytree(base_dir, resolved_target)

    focus_section = _build_focus_section(interest_focus, ignore_topics)
    updated_count = 0
    for profile_id in ALL_5_PROFILES:
        analysis_path = resolved_target / profile_id / "analysis.md"
        if analysis_path.is_file():
            existing = analysis_path.read_text(encoding="utf-8")
            analysis_path.write_text(existing.rstrip() + focus_section, encoding="utf-8")
            updated_count += 1

    processing["profiles_dir"] = runtime_profiles_dir
    return updated_count


def merge_gist_payload(
    base_config: dict[str, Any],
    payload: dict[str, Any],
    runtime_profiles_dir: str,
) -> tuple[dict[str, Any], dict[str, int]]:
    config = json.loads(json.dumps(base_config))
    sources = config.setdefault("sources", {})
    stats: dict[str, int] = {
        "google_news": 0,
        "bluesky_keywords": 0,
        "rss_added": 0,
        "rss_disabled": 0,
        "github_repos_added": 0,
        "github_users_added": 0,
        "telegram_added": 0,
        "twitter_users_added": 0,
        "digest_overrides": 0,
        "profiles_updated": 0,
    }

    keywords = payload.get("keywords")
    if isinstance(keywords, dict):
        # Google News keyword query
        raw_gnews = keywords.get("google_news")
        gnews_query = ""
        if isinstance(raw_gnews, str):
            gnews_query = raw_gnews.strip()
        elif isinstance(raw_gnews, list):
            parts = _clean_str_list(raw_gnews)
            gnews_query = " OR ".join(parts)
        if gnews_query:
            sources["google_news"] = {
                "enabled": True,
                "query": gnews_query,
                "language": "en",
                "country": "US",
                "max_results": 30,
                "category": "keyword-news",
                "profile": list(ALL_5_PROFILES),
            }
            stats["google_news"] = 1

        # Bluesky keyword search
        bsky_keywords = _clean_str_list(keywords.get("bluesky"))
        if bsky_keywords:
            existing_bsky = sources.get("bluesky") if isinstance(sources.get("bluesky"), dict) else {}
            existing_users = existing_bsky.get("users") if isinstance(existing_bsky.get("users"), list) else []
            sources["bluesky"] = {
                "enabled": True,
                "api_base": existing_bsky.get("api_base", "https://public.api.bsky.app"),
                "users": existing_users,
                "keywords": [
                    {
                        "query": q,
                        "enabled": True,
                        "fetch_limit": 15,
                        "min_likes": 5,
                        "lang": "en",
                        "sort": "latest",
                        "profile": list(ALL_5_PROFILES),
                    }
                    for q in bsky_keywords
                ],
            }
            stats["bluesky_keywords"] = len(bsky_keywords)

    # RSS additions
    rss_list = sources.setdefault("rss", [])
    if not isinstance(rss_list, list):
        rss_list = []
        sources["rss"] = rss_list
    existing_rss_urls = {
        _norm_url(str(entry.get("url", "")))
        for entry in rss_list
        if isinstance(entry, dict) and entry.get("url")
    }
    raw_rss_add = payload.get("rss_add")
    if isinstance(raw_rss_add, list):
        for entry in raw_rss_add:
            if isinstance(entry, str):
                url = entry.strip()
                if not url:
                    continue
                norm = _norm_url(url)
                if norm in existing_rss_urls:
                    continue
                rss_list.append(
                    {
                        "name": _host_name(url),
                        "url": url,
                        "enabled": True,
                        "category": "custom-rss",
                        "profile": list(ALL_5_PROFILES),
                    }
                )
                existing_rss_urls.add(norm)
                stats["rss_added"] += 1
            elif isinstance(entry, dict):
                url = str(entry.get("url", "")).strip()
                if not url:
                    continue
                norm = _norm_url(url)
                if norm in existing_rss_urls:
                    continue
                item: dict[str, Any] = {
                    "name": str(entry.get("name") or "").strip() or _host_name(url),
                    "url": url,
                    "enabled": True,
                    "category": str(entry.get("category") or "").strip() or "custom-rss",
                    "profile": entry.get("profile") if entry.get("profile") else list(ALL_5_PROFILES),
                }
                extractor = str(entry.get("content_extractor") or "").strip()
                if extractor:
                    item["content_extractor"] = extractor
                rss_list.append(item)
                existing_rss_urls.add(norm)
                stats["rss_added"] += 1

    # RSS disable
    rss_disable = _clean_str_list(payload.get("rss_disable"))
    if rss_disable:
        needles = [s.lower() for s in rss_disable]
        for entry in rss_list:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name", "")).lower()
            url = str(entry.get("url", "")).lower()
            if any(needle in name or needle in url for needle in needles):
                if entry.get("enabled", True):
                    entry["enabled"] = False
                    stats["rss_disabled"] += 1

    # GitHub additions
    github_list = sources.setdefault("github", [])
    if not isinstance(github_list, list):
        github_list = []
        sources["github"] = github_list
    existing_repos = {
        (str(e.get("owner", "")).lower(), str(e.get("repo", "")).lower())
        for e in github_list
        if isinstance(e, dict) and e.get("type") == "repo_releases"
    }
    for raw_repo in _clean_str_list(payload.get("github_repos_add")):
        cleaned = raw_repo.strip("/")
        if "/" not in cleaned:
            print(f"[gist] Skipping invalid github_repos_add entry: {raw_repo!r}")
            continue
        owner, repo = [part.strip() for part in cleaned.split("/", 1)]
        if not owner or not repo or "/" in repo:
            print(f"[gist] Skipping invalid github_repos_add entry: {raw_repo!r}")
            continue
        key = (owner.lower(), repo.lower())
        if key in existing_repos:
            continue
        github_list.append(
            {
                "type": "repo_releases",
                "owner": owner,
                "repo": repo,
                "enabled": True,
                "category": "oss",
                "profile": "dev-ecosystem",
            }
        )
        existing_repos.add(key)
        stats["github_repos_added"] += 1

    existing_gh_users = {
        str(e.get("username", "")).lower()
        for e in github_list
        if isinstance(e, dict) and e.get("type") == "user_events"
    }
    for raw_user in _clean_str_list(payload.get("github_users_add")):
        username = raw_user.lstrip("@").strip()
        if not username:
            continue
        if username.lower() in existing_gh_users:
            continue
        github_list.append(
            {
                "type": "user_events",
                "username": username,
                "enabled": True,
                "category": "oss",
                "profile": list(ALL_5_PROFILES),
            }
        )
        existing_gh_users.add(username.lower())
        stats["github_users_added"] += 1

    # Telegram additions
    tg_add = _clean_str_list(payload.get("telegram_channels_add"))
    if tg_add:
        tg = sources.setdefault("telegram", {"enabled": True, "channels": []})
        if not isinstance(tg, dict):
            tg = {"enabled": True, "channels": []}
            sources["telegram"] = tg
        channels = tg.setdefault("channels", [])
        if not isinstance(channels, list):
            channels = []
            tg["channels"] = channels
        existing_channels = {
            str(c.get("channel", "")).lstrip("@").lower()
            for c in channels
            if isinstance(c, dict)
        }
        for raw_ch in tg_add:
            ch = raw_ch.lstrip("@").strip()
            if not ch or ch.lower() in existing_channels:
                continue
            channels.append(
                {
                    "channel": ch,
                    "enabled": True,
                    "fetch_limit": 20,
                    "category": "custom-telegram",
                    "profile": list(ALL_5_PROFILES),
                }
            )
            existing_channels.add(ch.lower())
            stats["telegram_added"] += 1
        if stats["telegram_added"] > 0:
            tg["enabled"] = True

    # Twitter users merge (enabled only if APIFY_TOKEN present)
    tw_users_add = [u.lstrip("@").strip() for u in _clean_str_list(payload.get("twitter_users"))]
    tw_users_add = [u for u in tw_users_add if u]
    if tw_users_add:
        tw = sources.get("twitter")
        if not isinstance(tw, dict):
            tw = {
                "enabled": False,
                "mode": "apify",
                "users": [],
                "keywords": [],
                "fetch_limit": 10,
                "category": "x-primary",
                "profile": list(ALL_5_PROFILES),
            }
            sources["twitter"] = tw
        existing_tw = tw.setdefault("users", [])
        existing_tw_lower = {str(u).lstrip("@").lower() for u in existing_tw}
        for user in tw_users_add:
            if user.lower() not in existing_tw_lower:
                existing_tw.append(user)
                existing_tw_lower.add(user.lower())
                stats["twitter_users_added"] += 1
        if os.getenv("APIFY_TOKEN", "").strip():
            tw["enabled"] = True
        else:
            tw["enabled"] = False
            print("[gist] Note: twitter_users merged, but sources.twitter remains disabled (APIFY_TOKEN not set).")

    # Digest overrides
    digest_override = payload.get("digest")
    if isinstance(digest_override, dict):
        max_items = digest_override.get("max_items")
        if _is_positive_int(max_items):
            config.setdefault("digest", {})["max_items"] = max_items
            stats["digest_overrides"] += 1
        time_window = digest_override.get("time_window_hours")
        if _is_positive_int(time_window):
            config.setdefault("collection", {})["time_window_hours"] = time_window
            stats["digest_overrides"] += 1

    # Dynamic personal focus via runtime profiles
    interest_focus = _clean_str_list(payload.get("interest_focus"))
    ignore_topics = _clean_str_list(payload.get("ignore_topics"))
    if interest_focus or ignore_topics:
        stats["profiles_updated"] = _apply_runtime_profiles(
            config, runtime_profiles_dir, interest_focus, ignore_topics
        )

    return config, stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply dynamic Horizon config from a GitHub Gist.")
    parser.add_argument("--config", default="data/config.json", help="Path to Horizon config JSON")
    parser.add_argument(
        "--gist-url",
        default=os.getenv("HORIZON_GIST_URL", ""),
        help="Raw GitHub Gist URL (defaults to HORIZON_GIST_URL env var)",
    )
    parser.add_argument(
        "--runtime-profiles-dir",
        default="data/runtime-profiles",
        help="Directory for runtime profile copies when interest_focus/ignore_topics are set",
    )
    args = parser.parse_args()

    gist_url = (args.gist_url or "").strip()
    if not gist_url:
        print("[gist] HORIZON_GIST_URL is not set; using base config unchanged.")
        return 0

    config_path = Path(args.config)
    if not config_path.is_file():
        print(f"[gist] Warning: config file not found: {config_path}")
        return 0

    try:
        resp = httpx.get(_append_cache_buster(gist_url), timeout=15.0, follow_redirects=True)
        resp.raise_for_status()
        payload = resp.json()
    except httpx.HTTPError as exc:
        print(f"[gist] Warning: failed to fetch Gist ({type(exc).__name__}); keeping base config.")
        return 0
    except ValueError as exc:
        print(f"[gist] Warning: Gist did not return valid JSON ({exc}); keeping base config.")
        return 0

    if not isinstance(payload, dict):
        print("[gist] Warning: Gist JSON root must be an object; keeping base config.")
        return 0

    try:
        base_config = json.loads(config_path.read_text(encoding="utf-8"))
        merged_config, stats = merge_gist_payload(base_config, payload, args.runtime_profiles_dir)
        validated = Config.model_validate(merged_config)
        ProfileRegistry.from_config(validated, base_dir=REPO_ROOT)
    except Exception as exc:
        print(f"[gist] Warning: merged config failed validation ({exc}); keeping base config.")
        return 0

    config_path.write_text(
        json.dumps(merged_config, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        "[gist] Applied dynamic config: "
        + ", ".join(f"{k}={v}" for k, v in stats.items() if v)
        if any(stats.values())
        else "[gist] Fetched Gist successfully; no overrides applied."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
