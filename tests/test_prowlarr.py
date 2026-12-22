import pytest
import respx
from httpx import Response

import prowlarr
from config import settings


@pytest.fixture(autouse=True)
async def _client_lifecycle():
    prowlarr.startup()
    yield
    await prowlarr.shutdown()


@respx.mock
async def test_search_books_filters_non_ebook_categories():
    respx.get(f"{settings.prowlarr_url}/api/v1/search").mock(
        return_value=Response(
            200,
            json=[
                {
                    "guid": "1",
                    "title": "Un Livre EPUB",
                    "size": 1000,
                    "seeders": 5,
                    "leechers": 1,
                    "indexer": "TestIndexer",
                    "magnetUrl": "magnet:?xt=urn:btih:aaa",
                    "categories": [{"id": 7020, "name": "Ebooks"}],
                    "publishDate": "2020-01-01",
                },
                {
                    "guid": "2",
                    "title": "Un Film",
                    "size": 5000,
                    "seeders": 50,
                    "leechers": 2,
                    "indexer": "TestIndexer",
                    "magnetUrl": "magnet:?xt=urn:btih:bbb",
                    "categories": [{"id": 2000, "name": "Movies"}],
                    "publishDate": "2021-01-01",
                },
            ],
        )
    )

    results = await prowlarr.search_books("test")

    assert [r["title"] for r in results] == ["Un Livre EPUB"]


@respx.mock
async def test_search_books_sorts_by_seeders_desc():
    def item(guid, title, seeders):
        return {
            "guid": guid,
            "title": title,
            "size": 1,
            "seeders": seeders,
            "leechers": 0,
            "indexer": "I",
            "magnetUrl": f"magnet:?xt=urn:btih:{guid}",
            "categories": [],
            "publishDate": "",
        }

    respx.get(f"{settings.prowlarr_url}/api/v1/search").mock(
        return_value=Response(
            200,
            json=[
                item("aaa", "Livre A", 2),
                item("bbb", "Livre B", 20),
                item("ccc", "Livre C", 10),
            ],
        )
    )

    results = await prowlarr.search_books("test")

    assert [r["title"] for r in results] == ["Livre B", "Livre C", "Livre A"]


@respx.mock
async def test_search_books_skips_items_without_magnet():
    respx.get(f"{settings.prowlarr_url}/api/v1/search").mock(
        return_value=Response(
            200,
            json=[
                {
                    "guid": "1",
                    "title": "Sans magnet",
                    "size": 1,
                    "seeders": 1,
                    "leechers": 0,
                    "indexer": "I",
                    "categories": [],
                    "publishDate": "",
                },
            ],
        )
    )

    results = await prowlarr.search_books("test")

    assert results == []


@respx.mock
async def test_search_books_caches_download_link_by_guid():
    respx.get(f"{settings.prowlarr_url}/api/v1/search").mock(
        return_value=Response(
            200,
            json=[
                {
                    "guid": "torznab-42",
                    "title": "Livre sans magnet direct",
                    "size": 100,
                    "seeders": 3,
                    "leechers": 0,
                    "indexer": "I",
                    "downloadUrl": f"{settings.prowlarr_url}/download?id=42",
                    "categories": [],
                    "publishDate": "",
                },
            ],
        )
    )

    results = await prowlarr.search_books("test")

    assert "magnet" not in results[0]
    assert prowlarr.get_download_link(results[0]["guid"]) == f"{settings.prowlarr_url}/download?id=42"


@respx.mock
async def test_search_books_never_exposes_the_indexer_key():
    item = {
        "guid": "https://indexeur.test/api?t=get&id=ABC&apikey=secret",
        "title": "Un Livre",
        "downloadUrl": "http://prowlarr.test/download?apikey=secret",
        "infoUrl": "https://indexeur.test/abc?apikey=secret",
        "categories": [],
    }
    respx.get(f"{settings.prowlarr_url}/api/v1/search").mock(
        return_value=Response(200, json=[item, {**item, "infoHash": "ABC123"}])
    )

    results = await prowlarr.search_books("test")

    assert "secret" not in str(results)
    assert results[1]["guid"] == "abc123"
    assert all(prowlarr.get_download_link(r["guid"]) == item["downloadUrl"] for r in results)


def test_get_download_link_returns_none_for_unknown_guid():
    assert prowlarr.get_download_link("guid-jamais-vu-par-une-recherche") is None
