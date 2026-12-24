import json

import pytest
import respx
from fastapi.testclient import TestClient
from httpx import Response

import c411
import main
import metadata
import popular
import search
import tracking
from config import settings

VERITY = {"title": "Verity", "authors": ["Colleen Hoover"], "genres": [], "isbn": ""}


def found(info_hash, title, seeders=5):
    return {
        "guid": f"https://c411.org/api?id={info_hash}&apikey=secret", "infoHash": info_hash, "title": title,
        "size": 1000, "seeders": seeders, "indexer": "C411", "downloadUrl": "http://prowlarr/dl", "categories": [],
    }


def apple(track_id, title, author):
    return {"kind": "ebook", "trackId": track_id, "trackName": title, "artistName": author, "artworkUrl100": "https://img.test/100x100bb.jpg"}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "c411_api_key", "cle")
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    monkeypatch.setattr(settings, "library_url", "https://livres.test")
    monkeypatch.setattr(metadata, "ITUNES_DELAY", 0)
    monkeypatch.setattr(popular, "_library", [VERITY])
    monkeypatch.setattr(popular, "_docked", [])
    monkeypatch.setattr(main.limiter, "enabled", False)
    search._books.clear()
    search._results.clear()

    async def nothing():
        return None

    monkeypatch.setattr(popular, "_run", nothing)
    with TestClient(main.app) as test_client:
        yield test_client


def mock_services(results=(), items=(), torrents=()):
    respx.post(f"{settings.qbit_url}/api/v2/auth/login").mock(return_value=Response(204))
    respx.get(f"{settings.qbit_url}/api/v2/torrents/info").mock(return_value=Response(200, json=list(torrents)))
    respx.get(f"{settings.prowlarr_url}/api/v1/search").mock(return_value=Response(200, json=list(results)))
    respx.get(f"{metadata.ITUNES_URL}/search").mock(return_value=Response(200, json={"results": list(items)}))
    return respx.post(f"{settings.qbit_url}/api/v2/torrents/add").mock(return_value=Response(200, text="Ok."))


# ── Recherche ─────────────────────────────────────────────

@respx.mock
def test_editions_of_a_book_are_grouped_and_marked(client):
    mock_services(
        [
            found("aa", "Verity.Colleen.Hoover.2020.FR.[EPUB]-NOTAG", 3),
            found("bb", "Colleen Hoover - Verity (2018).epub", 9),
            found("cc", "La.Prof.Freida.McFadden.2025.FR.[EPUB]-NOTAG"),
        ],
        [apple(1, "Verity", "Colleen Hoover"), apple(2, "La prof", "Freida McFadden")],
        [{"hash": "BB"}],
    )
    response = client.get("/api/search?q=test")
    verity, prof = response.json()["results"]
    assert [(e["id"], e["requested"]) for e in verity["editions"]] == [("bb", True), ("aa", False)]
    assert (verity["owned"], verity["book_url"]) == (True, "https://livres.test/?q=Verity")
    assert (prof["title"], prof["owned"], prof["cover"]) == ("La prof", False, "/api/covers/2.jpg")
    assert "secret" not in response.text


@respx.mock
def test_bundles_are_never_taken_for_a_single_book(client):
    mock_services([found("aa", "Verity.Colleen.Hoover.INTEGRALE.FR.[EPUB]-NOTAG")], [apple(1, "Verity", "Colleen Hoover")])
    (bundle,) = client.get("/api/search?q=test").json()["results"]
    assert bundle["editions"][0]["bundle"] is True
    assert (bundle["owned"], bundle["cover"], bundle["incomplete"]) == (False, None, False)


@respx.mock
def test_search_survives_without_apple_nor_qbittorrent(client):
    mock_services([found("aa", "La.Prof.Freida.McFadden.2025.FR.[EPUB]-NOTAG")])
    respx.get(f"{metadata.ITUNES_URL}/search").mock(return_value=Response(503))
    respx.get(f"{settings.qbit_url}/api/v2/torrents/info").mock(return_value=Response(500))
    (book,) = client.get("/api/search?q=test").json()["results"]
    assert (book["title"], book["incomplete"]) == ("La Prof Freida McFadden", True)


@respx.mock
def test_missing_details_are_fetched_on_demand(client):
    mock_services([found("aa", "Destruction.D'un.Coeur.Stefan.Zweig.1927.FR.[EPUB]-NOTAG")])
    respx.get(f"{c411.BASE_URL}/api/torrents/aa").mock(
        return_value=Response(200, json={"description": "<p>Titre : Destruction d'un cœur</p><p>Auteur : Stefan Zweig</p>"})
    )
    client.get("/api/search?q=test")
    details = client.get("/api/search/aa").json()
    assert (details["title"], details["author"], details["incomplete"]) == ("Destruction d'un cœur", "Stefan Zweig", False)
    assert client.get("/api/search/inconnu").status_code == 404


@respx.mock
def test_only_known_covers_are_downloaded(client):
    mock_services([found("aa", "Verity.Colleen.Hoover.2020.FR.[EPUB]-NOTAG")], [apple(1, "Verity", "Colleen Hoover")])
    image = respx.get("https://img.test/480x720bb.jpg").mock(
        return_value=Response(200, content=b"jpg", headers={"Content-Type": "image/jpeg"})
    )
    client.get("/api/search?q=test")
    assert [client.get("/api/covers/1.jpg").content for _ in range(2)] == [b"jpg", b"jpg"]
    assert image.call_count == 1
    assert client.get("/api/covers/99.jpg").status_code == 404


@respx.mock
def test_download_refuses_a_book_already_requested(client):
    add = mock_services([found("aa", "Un.Livre.FR.[EPUB]-X"), found("bb", "Autre.Livre.FR.[EPUB]-X")], torrents=[{"hash": "aa"}])
    client.get("/api/search?q=test")
    refused = client.post("/api/download", json={"guid": "aa"})
    assert (refused.status_code, refused.json()["detail"]) == (409, "Ce livre a déjà été demandé")
    assert not add.called
    assert client.post("/api/download", json={"guid": "bb"}).json() == {"success": True}


# ── Reconnaissance en rayon ───────────────────────────────

@pytest.mark.parametrize(("release", "title", "author", "expected"), [
    ("Dungeon Crawler Carl, tome 5 - La Mascarade du boucher (Matt Dinniman).epub", "La Mascarade du boucher", "Matt Dinniman", True),
    ("Donato Carrisi - L'écorchée.epub", "L'Ecorchée - Le chuchoteur 2", "Donato Carrisi", True),
    ("La.Fin.Du.Jeu.Jean.Test.FR.[EPUB]-X", "Le Jeu", "Jean Test", False),
    ("La.Femme.De.Menage.T03.Freida.McFadden.FR.[EPUB]-X", "La femme de ménage - Tome 1", "Freida McFadden", False),
    ("Verity.Un.Autre.FR.[EPUB]-X", "Verity", "Colleen Hoover", False),
])
def test_library_book_is_found_from_a_release_name(release, title, author, expected):
    profile = popular.Profile([{"title": title, "authors": [author], "genres": [], "isbn": ""}])
    assert (profile.find(release) is not None) is expected


# ── Suivi ─────────────────────────────────────────────────

def torrent(name, state="stalledUP", progress=1, completed_on=0):
    return {"hash": "aa", "name": name, "state": state, "progress": progress, "added_on": 0, "completed_on": completed_on}


@pytest.mark.parametrize(("item", "stage"), [
    (torrent("Livre.Inconnu.FR.[EPUB]-X", "stalledDL", 0), "requested"),
    (torrent("Livre.Inconnu.FR.[EPUB]-X", "downloading", 0.4), "downloading"),
    (torrent("Livre.Inconnu.FR.[EPUB]-X", completed_on=9e9), "arriving"),
    (torrent("Livre.En.Attente.FR.[EPUB]-X"), "review"),
    (torrent("Livre.En.Attente.FR.[EPUB]-X", completed_on=9e9), "arriving"),
    (torrent("Livre.Inconnu.FR.[EPUB]-X"), "downloaded"),
    (torrent("Livre.Inconnu.FR.[EPUB]-X", "missingFiles", 0.4), "error"),
    (torrent("Verity.Colleen.Hoover.FR.[EPUB]-X"), "available"),
    (torrent("Verity.Colleen.Hoover.FR.[EPUB]-X", "downloading", 0.4), "downloading"),
    (torrent("Verity.Colleen.Hoover.INTEGRALE.FR.[EPUB]-X"), "downloaded"),
])
def test_stages(monkeypatch, item, stage):
    monkeypatch.setattr(popular, "_library", [VERITY])
    monkeypatch.setattr(popular, "_docked", ["Livre.En.Attente.FR.[EPUB]-X.epub"])
    assert tracking._describe([item])[0]["stage"] == stage


def test_requests_survive_a_restart(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    monkeypatch.setitem(search._books, "aa", {"title": "Verity", "author": "Colleen Hoover", "isbn": "", "itunes_id": 1})
    tracking.startup()
    tracking.remember("aa")
    search._books.clear()
    tracking.startup()
    assert json.loads((tmp_path / "requests.json").read_text())["aa"]["title"] == "Verity"
    assert tracking._describe([torrent("nom illisible")])[0]["title"] == "Verity"
