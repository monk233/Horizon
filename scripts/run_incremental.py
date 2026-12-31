#!/usr/bin/env python3
"""Run Horizon incrementally with per-day Beijing-time state caching.

Each run fetches only recent items (3h window when today's state already exists,
12h on day rollover, or full configured window on cold start / --force-full),
filters out items already seen today (and yesterday to prevent rollover dupes),
scores and enriches ONLY the new items, merges them with today's cached enriched
items, and republishes the same-day digest only when the final list changes.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path
from typing import Any, Callable, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.common.media import resolve_item_images
from src.models import Config, ContentItem
from src.orchestrator import HorizonOrchestrator
from src.processing.deduplication import deduplication_url_key
from src.scrapers.base import URL_IS_FALLBACK_KEY
from src.storage.manager import StorageManager


def _get_timezone(offset_hours: int = 8) -> tzinfo:
    if offset_hours == 8:
        try:
            return ZoneInfo("Asia/Shanghai")
        except ZoneInfoNotFoundError:
            pass
    return timezone(timedelta(hours=offset_hours))


def item_dedup_keys(item: ContentItem) -> list[str]:
    keys = [f"id:{item.id}"]
    if not item.metadata.get(URL_IS_FALLBACK_KEY):
        url_key = "|".join(str(part) for part in deduplication_url_key(str(item.url)))
        keys.append(f"url:{url_key}")
    return keys


def is_enriched_for_languages(item: ContentItem, languages: list[str]) -> bool:
    if not item.processing:
        return False
    artifacts = item.processing.artifacts
    return all(lang in artifacts for lang in languages)


def _state_path(state_dir: Path, date_str: str) -> Path:
    return state_dir / f"{date_str}.json"


def _load_state(path: Path) -> Optional[dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"[incremental] Warning: failed to read state {path.name} ({exc}); ignoring.")
        return None
    if not isinstance(data, dict):
        return None
    return data


def _save_state(
    path: Path,
    *,
    date_str: str,
    now_local: datetime,
    total_fetched: int,
    seen_keys: set[str],
    enriched_items: list[ContentItem],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "date": date_str,
        "updated_at": now_local.isoformat(),
        "total_fetched": total_fetched,
        "seen_keys": sorted(seen_keys),
        "enriched_items": [item.model_dump(mode="json") for item in enriched_items],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _prune_old_states(state_dir: Path, today_date: datetime.date, retention_days: int) -> int:
    if retention_days <= 0 or not state_dir.is_dir():
        return 0
    cutoff = today_date - timedelta(days=retention_days)
    removed = 0
    for path in state_dir.glob("*.json"):
        try:
            file_date = datetime.strptime(path.stem, "%Y-%m-%d").date()
        except ValueError:
            continue
        if file_date < cutoff:
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
    return removed


def _parse_enriched_items(raw_items: Any) -> list[ContentItem]:
    if not isinstance(raw_items, list):
        return []
    parsed: list[ContentItem] = []
    for entry in raw_items:
        try:
            parsed.append(ContentItem.model_validate(entry))
        except Exception as exc:
            print(f"[incremental] Warning: skipping invalid cached item ({exc}).")
    return parsed


def _write_github_output(result: dict[str, Any]) -> None:
    output_path = os.getenv("GITHUB_OUTPUT", "").strip()
    if not output_path:
        return
    published_str = "true" if result.get("published") else "false"
    digest_date = str(result.get("date") or "")
    with open(output_path, "a", encoding="utf-8") as fh:
        fh.write(f"published={published_str}\n")
        if digest_date:
            fh.write(f"digest_date={digest_date}\n")


async def _default_resolve_images(items: list[ContentItem]) -> None:
    async with httpx.AsyncClient(follow_redirects=True) as media_client:
        await resolve_item_images(items, media_client)


async def run_incremental(
    *,
    config: Config,
    state_dir: Path,
    incremental_hours: int = 3,
    rollover_hours: int = 12,
    retention_days: int = 7,
    force_full: bool = False,
    tz_offset_hours: int = 8,
    orchestrator: Optional[HorizonOrchestrator] = None,
    now: Optional[datetime] = None,
    image_resolver: Optional[Callable[[list[ContentItem]], Any]] = None,
) -> dict[str, Any]:
    local_tz = _get_timezone(tz_offset_hours)
    now_utc = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    now_local = now_utc.astimezone(local_tz)
    today_date = now_local.date()
    today_str = today_date.isoformat()
    yesterday_str = (today_date - timedelta(days=1)).isoformat()

    pruned = _prune_old_states(state_dir, today_date, retention_days)
    if pruned:
        print(f"[incremental] Pruned {pruned} state file(s) older than {retention_days} days.")

    today_path = _state_path(state_dir, today_str)
    yesterday_path = _state_path(state_dir, yesterday_str)
    today_state = None if force_full else _load_state(today_path)
    yesterday_state = None if force_full else _load_state(yesterday_path)

    yesterday_keys: set[str] = set()
    if yesterday_state and isinstance(yesterday_state.get("seen_keys"), list):
        yesterday_keys = {k for k in yesterday_state["seen_keys"] if isinstance(k, str)}

    if force_full:
        today_seen_keys: set[str] = set()
        existing_enriched: list[ContentItem] = []
        prior_total_fetched = 0
        exclude_keys: set[str] = set()
        window_hours = config.collection.time_window_hours
        mode = "force_full"
    elif today_state is not None:
        today_seen_keys = {
            k for k in (today_state.get("seen_keys") or []) if isinstance(k, str)
        }
        existing_enriched = _parse_enriched_items(today_state.get("enriched_items"))
        prior_total_fetched = int(today_state.get("total_fetched") or 0)
        exclude_keys = set(today_seen_keys) | yesterday_keys
        window_hours = incremental_hours
        mode = "incremental"
    elif yesterday_state is not None:
        today_seen_keys = set()
        existing_enriched = []
        prior_total_fetched = 0
        exclude_keys = set(yesterday_keys)
        window_hours = rollover_hours
        mode = "rollover"
    else:
        today_seen_keys = set()
        existing_enriched = []
        prior_total_fetched = 0
        exclude_keys = set()
        window_hours = config.collection.time_window_hours
        mode = "cold_start"

    if orchestrator is None:
        storage = StorageManager()
        orchestrator = HorizonOrchestrator(config, storage, base_dir=REPO_ROOT)

    since = now_utc - timedelta(hours=window_hours)
    print(
        f"[incremental] Date={today_str} (UTC+8) mode={mode} window={window_hours}h "
        f"cached_enriched={len(existing_enriched)} exclude_keys={len(exclude_keys)}"
    )

    report, merged_items = await orchestrator.collect_for_digest(since)
    if report.status == "failure":
        raise RuntimeError(report.failure_message())

    new_items = [
        item for item in merged_items if not (set(item_dedup_keys(item)) & exclude_keys)
    ]
    if not new_items:
        print("[incremental] No new items found; skipping AI and publish.")
        return {
            "published": False,
            "reason": "no_new_items",
            "date": today_str,
            "mode": mode,
            "window_hours": window_hours,
            "new_items": 0,
            "total_items": len(existing_enriched),
        }

    print(f"[incremental] Found {len(new_items)} new item(s) out of {len(merged_items)} fetched.")
    for item in new_items:
        today_seen_keys.update(item_dedup_keys(item))
    total_fetched = prior_total_fetched + len(new_items)

    analyzed_new = await orchestrator.analyze_items(new_items)
    new_eligible = [item for item in analyzed_new if orchestrator.passes_profile_filter(item)]
    if not new_eligible:
        _save_state(
            today_path,
            date_str=today_str,
            now_local=now_local,
            total_fetched=total_fetched,
            seen_keys=today_seen_keys,
            enriched_items=existing_enriched,
        )
        print("[incremental] New items did not pass threshold; state saved, skipping publish.")
        return {
            "published": False,
            "reason": "none_eligible",
            "date": today_str,
            "mode": mode,
            "window_hours": window_hours,
            "new_items": len(new_items),
            "total_items": len(existing_enriched),
        }

    combined = list(existing_enriched) + list(new_eligible)
    selected = await orchestrator.filter_items(combined, topic_dedup=True, apply_balance=True)

    languages = config.ai.languages
    to_enrich = [
        item for item in selected.items if not is_enriched_for_languages(item, languages)
    ]
    if to_enrich:
        print(f"[incremental] Enriching {len(to_enrich)} new selected item(s)...")
        enrichment = await orchestrator.enrich_items(to_enrich)
        if enrichment.status == "failure" and not existing_enriched:
            raise RuntimeError(
                f"Enrichment failed for all {len(to_enrich)} selected items: "
                + ", ".join(enrichment.failed_ids)
            )
        resolver = image_resolver or _default_resolve_images
        await resolver(to_enrich)

    final_items = [
        item
        for item in selected.items
        if item.processing and any(lang in item.processing.artifacts for lang in languages)
    ]
    if not final_items:
        _save_state(
            today_path,
            date_str=today_str,
            now_local=now_local,
            total_fetched=total_fetched,
            seen_keys=today_seen_keys,
            enriched_items=existing_enriched,
        )
        print("[incremental] No enriched items available; state saved, skipping publish.")
        return {
            "published": False,
            "reason": "no_enriched_items",
            "date": today_str,
            "mode": mode,
            "window_hours": window_hours,
            "new_items": len(new_items),
            "newly_enriched": len(to_enrich),
            "total_items": 0,
        }

    unchanged = not to_enrich and [i.id for i in final_items] == [i.id for i in existing_enriched]
    if unchanged:
        _save_state(
            today_path,
            date_str=today_str,
            now_local=now_local,
            total_fetched=total_fetched,
            seen_keys=today_seen_keys,
            enriched_items=final_items,
        )
        print("[incremental] Final digest unchanged; state saved, skipping publish.")
        return {
            "published": False,
            "reason": "unchanged",
            "date": today_str,
            "mode": mode,
            "window_hours": window_hours,
            "new_items": len(new_items),
            "newly_enriched": 0,
            "total_items": len(final_items),
        }

    _save_state(
        today_path,
        date_str=today_str,
        now_local=now_local,
        total_fetched=total_fetched,
        seen_keys=today_seen_keys,
        enriched_items=final_items,
    )
    await orchestrator.publisher.publish(
        final_items,
        total_fetched=total_fetched,
        date=today_str,
    )
    print(
        f"[incremental] Published {today_str} digest: "
        f"total={len(final_items)}, newly_enriched={len(to_enrich)}, total_fetched={total_fetched}."
    )
    return {
        "published": True,
        "date": today_str,
        "mode": mode,
        "window_hours": window_hours,
        "new_items": len(new_items),
        "newly_enriched": len(to_enrich),
        "total_items": len(final_items),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Horizon incrementally with daily state caching.")
    parser.add_argument("--config", default="data/config.json", help="Path to Horizon config JSON")
    parser.add_argument("--state-dir", default="data/daily-state", help="Directory for daily state JSON files")
    parser.add_argument("--incremental-hours", type=int, default=3, help="Fetch window on warm hourly runs")
    parser.add_argument("--rollover-hours", type=int, default=12, help="Fetch window on first run of a new day")
    parser.add_argument("--retention-days", type=int, default=7, help="Days to retain old state files")
    parser.add_argument("--force-full", action="store_true", help="Ignore today's state and rebuild full window")
    parser.add_argument("--tz-offset-hours", type=int, default=8, help="Local timezone offset hours (default +8)")
    args = parser.parse_args()

    config = Config.model_validate_json(Path(args.config).read_text(encoding="utf-8"))
    result = asyncio.run(
        run_incremental(
            config=config,
            state_dir=Path(args.state_dir),
            incremental_hours=args.incremental_hours,
            rollover_hours=args.rollover_hours,
            retention_days=args.retention_days,
            force_full=args.force_full,
            tz_offset_hours=args.tz_offset_hours,
        )
    )
    _write_github_output(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
