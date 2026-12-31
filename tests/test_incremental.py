from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.run_incremental import item_dedup_keys, run_incremental
from src.models import (
    ClassificationResult,
    Config,
    ContentAnalysis,
    ContentArtifact,
    ContentBlock,
    ContentItem,
    ProcessingResult,
    SourceType,
)
from src.processing.filtering import BalancedDigestResult


def _make_config() -> Config:
    return Config.model_validate(
        {
            "ai": {
                "provider": "openai",
                "model": "test",
                "api_key_env": "TEST_API_KEY",
                "languages": ["zh"],
            },
            "sources": {},
            "collection": {"time_window_hours": 24},
        }
    )


def _make_item(
    item_id: str,
    *,
    score: float | None = None,
    enriched: bool = False,
    url: str | None = None,
) -> ContentItem:
    processing = None
    if score is not None or enriched:
        artifacts = {}
        if enriched:
            artifacts["zh"] = ContentArtifact(
                language="zh",
                title=f"标题 {item_id}",
                blocks=[
                    ContentBlock(id="summary", title="导语", content=f"导语 {item_id}", primary=True),
                    ContentBlock(id="details", title="正文", content=f"正文 {item_id}"),
                ],
            )
        processing = ProcessingResult(
            classification=ClassificationResult(profile="frontier-ai", method="source_override"),
            analysis=ContentAnalysis(score=score if score is not None else 8.0, reason="ok", summary=f"sum {item_id}"),
            artifacts=artifacts,
        )
    return ContentItem(
        id=item_id,
        source_type=SourceType.RSS,
        title=f"title {item_id}",
        url=url or f"https://example.com/{item_id}",
        content=f"body {item_id}",
        published_at=datetime(2026, 12, 31, 1, 0, tzinfo=timezone.utc),
        profile="frontier-ai",
        processing=processing,
    )


def _make_fake_orchestrator(
    fetched: list[ContentItem],
    *,
    score_map: dict[str, float] | None = None,
    threshold: float = 6.0,
) -> SimpleNamespace:
    captured_since: list[datetime] = []
    analyzed_batches: list[list[str]] = []
    enriched_batches: list[list[str]] = []
    published_calls: list[tuple[str, list[str], int]] = []

    async def collect_for_digest(since: datetime):
        captured_since.append(since)
        report = SimpleNamespace(status="success", total_fetched=len(fetched), failure_message=lambda: "")
        return report, list(fetched)

    async def analyze_items(items: list[ContentItem]):
        analyzed_batches.append([i.id for i in items])
        for item in items:
            s = (score_map or {}).get(item.id, 8.0)
            item.processing = ProcessingResult(
                classification=ClassificationResult(profile="frontier-ai", method="source_override"),
                analysis=ContentAnalysis(score=s, reason="scored", summary=f"sum {item.id}"),
            )
        return items

    def passes_profile_filter(item: ContentItem) -> bool:
        return bool(
            item.processing
            and item.processing.analysis
            and item.processing.analysis.score is not None
            and item.processing.analysis.score >= threshold
        )

    async def filter_items(items: list[ContentItem], *, topic_dedup: bool = True, apply_balance: bool = True):
        ordered = sorted(
            items,
            key=lambda i: i.processing.analysis.score if i.processing and i.processing.analysis and i.processing.analysis.score is not None else -1,
            reverse=True,
        )
        return SimpleNamespace(
            items=ordered,
            balanced_digest=BalancedDigestResult(items=ordered, enabled=True),
        )

    async def enrich_items(items: list[ContentItem]):
        enriched_batches.append([i.id for i in items])
        for item in items:
            assert item.processing is not None
            item.processing.artifacts["zh"] = ContentArtifact(
                language="zh",
                title=f"标题 {item.id}",
                blocks=[ContentBlock(id="summary", title="导语", content=f"导语 {item.id}", primary=True)],
            )
        return SimpleNamespace(status="success", succeeded_count=len(items), failed_count=0, failed_ids=[])

    async def publish(items: list[ContentItem], *, total_fetched: int, date: str):
        published_calls.append((date, [i.id for i in items], total_fetched))
        return []

    return SimpleNamespace(
        collect_for_digest=collect_for_digest,
        analyze_items=analyze_items,
        passes_profile_filter=passes_profile_filter,
        filter_items=filter_items,
        enrich_items=enrich_items,
        publisher=SimpleNamespace(publish=publish),
        captured_since=captured_since,
        analyzed_batches=analyzed_batches,
        enriched_batches=enriched_batches,
        published_calls=published_calls,
    )


def test_cold_start_uses_full_window_and_saves_state(tmp_path: Path) -> None:
    now = datetime(2026, 12, 31, 1, 30, tzinfo=timezone.utc)  # 09:30 CST
    orch = _make_fake_orchestrator([_make_item("a"), _make_item("b")], score_map={"a": 8.0, "b": 4.0})

    res = asyncio.run(
        run_incremental(
            config=_make_config(),
            state_dir=tmp_path,
            orchestrator=orch,
            now=now,
            image_resolver=AsyncMock(),
        )
    )

    assert res["published"] is True
    assert res["date"] == "2026-12-31"
    assert res["mode"] == "cold_start"
    assert orch.captured_since[0] == now - timedelta(hours=24)
    assert orch.analyzed_batches == [["a", "b"]]
    assert orch.enriched_batches == [["a"]]
    assert orch.published_calls == [("2026-12-31", ["a"], 2)]

    state_file = tmp_path / "2026-12-31.json"
    assert state_file.is_file()
    state = json.loads(state_file.read_text(encoding="utf-8"))
    assert state["date"] == "2026-12-31"
    assert len(state["enriched_items"]) == 1
    assert state["enriched_items"][0]["id"] == "a"


def test_warm_run_no_new_items_skips_ai_and_publish(tmp_path: Path) -> None:
    now = datetime(2026, 12, 31, 2, 17, tzinfo=timezone.utc)  # 10:17 CST
    existing = _make_item("a", score=8.0, enriched=True)
    (tmp_path / "2026-12-31.json").write_text(
        json.dumps(
            {
                "date": "2026-12-31",
                "updated_at": now.isoformat(),
                "total_fetched": 1,
                "seen_keys": item_dedup_keys(existing),
                "enriched_items": [existing.model_dump(mode="json")],
            }
        ),
        encoding="utf-8",
    )
    orch = _make_fake_orchestrator([_make_item("a")])

    res = asyncio.run(
        run_incremental(
            config=_make_config(),
            state_dir=tmp_path,
            orchestrator=orch,
            now=now,
            image_resolver=AsyncMock(),
        )
    )

    assert res["published"] is False
    assert res["reason"] == "no_new_items"
    assert orch.captured_since[0] == now - timedelta(hours=3)
    assert orch.analyzed_batches == []
    assert orch.enriched_batches == []
    assert orch.published_calls == []


def test_warm_run_only_low_score_items_saves_seen_keys_without_publishing(tmp_path: Path) -> None:
    now = datetime(2026, 12, 31, 3, 17, tzinfo=timezone.utc)  # 11:17 CST
    existing = _make_item("a", score=8.0, enriched=True)
    (tmp_path / "2026-12-31.json").write_text(
        json.dumps(
            {
                "date": "2026-12-31",
                "updated_at": now.isoformat(),
                "total_fetched": 1,
                "seen_keys": item_dedup_keys(existing),
                "enriched_items": [existing.model_dump(mode="json")],
            }
        ),
        encoding="utf-8",
    )
    low = _make_item("low")
    orch = _make_fake_orchestrator([_make_item("a"), low], score_map={"low": 3.0})

    res = asyncio.run(
        run_incremental(
            config=_make_config(),
            state_dir=tmp_path,
            orchestrator=orch,
            now=now,
            image_resolver=AsyncMock(),
        )
    )

    assert res["published"] is False
    assert res["reason"] == "none_eligible"
    assert orch.analyzed_batches == [["low"]]
    assert orch.enriched_batches == []
    assert orch.published_calls == []

    updated = json.loads((tmp_path / "2026-12-31.json").read_text(encoding="utf-8"))
    assert f"id:{low.id}" in updated["seen_keys"]
    assert updated["total_fetched"] == 2
    assert len(updated["enriched_items"]) == 1


def test_warm_run_new_high_score_item_enriches_only_new_and_merges(tmp_path: Path) -> None:
    now = datetime(2026, 12, 31, 4, 17, tzinfo=timezone.utc)  # 12:17 CST
    existing = _make_item("a", score=8.0, enriched=True)
    (tmp_path / "2026-12-31.json").write_text(
        json.dumps(
            {
                "date": "2026-12-31",
                "updated_at": now.isoformat(),
                "total_fetched": 1,
                "seen_keys": item_dedup_keys(existing),
                "enriched_items": [existing.model_dump(mode="json")],
            }
        ),
        encoding="utf-8",
    )
    orch = _make_fake_orchestrator([_make_item("a"), _make_item("b")], score_map={"b": 9.0})

    res = asyncio.run(
        run_incremental(
            config=_make_config(),
            state_dir=tmp_path,
            orchestrator=orch,
            now=now,
            image_resolver=AsyncMock(),
        )
    )

    assert res["published"] is True
    assert res["newly_enriched"] == 1
    assert res["total_items"] == 2
    assert orch.analyzed_batches == [["b"]]
    assert orch.enriched_batches == [["b"]]
    assert orch.published_calls == [("2026-12-31", ["b", "a"], 2)]


def test_day_rollover_excludes_yesterday_and_prunes_old_states(tmp_path: Path) -> None:
    now = datetime(2026, 12, 30, 16, 17, tzinfo=timezone.utc)  # 2026-12-31 00:17 CST
    old_file = tmp_path / "2026-12-20.json"
    old_file.write_text("{}", encoding="utf-8")

    yest_item = _make_item("yest", score=8.0, enriched=True)
    (tmp_path / "2026-12-30.json").write_text(
        json.dumps(
            {
                "date": "2026-12-30",
                "updated_at": now.isoformat(),
                "total_fetched": 1,
                "seen_keys": item_dedup_keys(yest_item),
                "enriched_items": [yest_item.model_dump(mode="json")],
            }
        ),
        encoding="utf-8",
    )
    orch = _make_fake_orchestrator([_make_item("yest"), _make_item("fresh")], score_map={"fresh": 8.5})

    res = asyncio.run(
        run_incremental(
            config=_make_config(),
            state_dir=tmp_path,
            orchestrator=orch,
            now=now,
            retention_days=7,
            image_resolver=AsyncMock(),
        )
    )

    assert not old_file.exists()
    assert res["published"] is True
    assert res["mode"] == "rollover"
    assert res["date"] == "2026-12-31"
    assert orch.captured_since[0] == now - timedelta(hours=12)
    assert orch.analyzed_batches == [["fresh"]]
    assert orch.published_calls == [("2026-12-31", ["fresh"], 1)]
