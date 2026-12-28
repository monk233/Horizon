import asyncio
from datetime import datetime, timezone

import httpx

from src.models import GitHubSourceConfig
from src.scrapers.github import GitHubScraper


def test_unpublished_releases_do_not_discard_published_releases():
    published = {
        "id": 2, "draft": False, "published_at": "2026-11-01T12:00:00Z",
        "tag_name": "v2", "html_url": "https://github.com/org/repo/releases/tag/v2",
        "author": {"login": "maintainer"}, "body": None,
    }
    releases = [
        {**published, "id": 1, "draft": True, "published_at": None},
        {**published, "id": 3, "published_at": None},
        published,
    ]

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json=releases)
        )) as client:
            scraper = GitHubScraper([GitHubSourceConfig(type="repo_releases", owner="org", repo="repo")], client)
            return await scraper.fetch(datetime(2026, 10, 31, tzinfo=timezone.utc))

    result = asyncio.run(run())
    assert result.status == "success"
    assert [item.title for item in result.items] == ["org/repo released v2"]
    assert result.items[0].content is None


def test_prerelease_and_alpha_nightly_tags_are_skipped():
    base = {
        "draft": False,
        "prerelease": False,
        "published_at": "2026-11-01T12:00:00Z",
        "html_url": "https://github.com/org/repo/releases/tag/v1",
        "author": {"login": "maintainer"},
        "body": "notes",
    }
    releases = [
        {**base, "id": 1, "tag_name": "v2.0.0", "prerelease": True},
        {**base, "id": 2, "tag_name": "rust-v0.181.0-alpha.32"},
        {**base, "id": 3, "tag_name": "v0.76.0-nightly.20261218.gd2cc59adf"},
        {**base, "id": 4, "tag_name": "v1.2.3-beta.1"},
        {**base, "id": 5, "tag_name": "v1.2.3-rc1"},
        {**base, "id": 6, "tag_name": "v1.2.3"},
    ]

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json=releases)
        )) as client:
            scraper = GitHubScraper([GitHubSourceConfig(type="repo_releases", owner="org", repo="repo")], client)
            return await scraper.fetch(datetime(2026, 10, 31, tzinfo=timezone.utc))

    result = asyncio.run(run())
    assert result.status == "success"
    assert [item.title for item in result.items] == ["org/repo released v1.2.3"]


def test_multiple_stable_releases_consolidate_into_one_item():
    base = {
        "draft": False,
        "prerelease": False,
        "author": {"login": "maintainer"},
    }
    releases = [
        {
            **base,
            "id": 1,
            "tag_name": "b13729",
            "published_at": "2026-11-01T08:00:00Z",
            "html_url": "https://github.com/ggml-org/llama.cpp/releases/tag/b13729",
            "body": "Vulkan low-bit MMVQ kernel\nMore details here",
        },
        {
            **base,
            "id": 2,
            "tag_name": "b13733",
            "published_at": "2026-11-01T10:00:00Z",
            "html_url": "https://github.com/ggml-org/llama.cpp/releases/tag/b13733",
            "body": "\n  BF16 activation option  ",
        },
        {
            **base,
            "id": 3,
            "tag_name": "b13735",
            "published_at": "2026-11-01T12:00:00Z",
            "html_url": "https://github.com/ggml-org/llama.cpp/releases/tag/b13735",
            "body": "Top-k sampling fast path",
        },
    ]

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json=releases)
        )) as client:
            scraper = GitHubScraper(
                [GitHubSourceConfig(type="repo_releases", owner="ggml-org", repo="llama.cpp")],
                client,
            )
            return await scraper.fetch(datetime(2026, 10, 31, tzinfo=timezone.utc))

    result = asyncio.run(run())
    assert result.status == "success"
    assert len(result.items) == 1
    item = result.items[0]
    assert item.title == "ggml-org/llama.cpp released b13735 (+2 more)"
    assert item.metadata["consolidated_releases"] == 3
    assert item.metadata["tag"] == "b13735"
    assert "Top-k sampling fast path" in item.content
    assert "- b13733: BF16 activation option" in item.content
    assert "- b13729: Vulkan low-bit MMVQ kernel" in item.content
