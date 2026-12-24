import json

import pytest
import respx
from fastapi.testclient import TestClient
from httpx import Response

import c411
import main
import metadata
import popular
import qbittorrent
from config import settings


def release(name="Un.Livre.Jean.Test.2026.FR.[EPUB]-X", completions=1000):
    return popular._slim_release({"name": name, "completions": completions, "seeders": completions // 5, "size": 1000})


def book(title, author, genres=(), **extra):
    return {"title": title, "author": author, "genres": list(genres), "synopsis": "", "isbn": "", "checked": 1, **extra}


def owned(title, *authors, genres=(), isbn=""):
    return {"title": title, "authors": list(authors), "genres": list(genres), "isbn": isbn}


# ── Popularité ────────────────────────────────────────────

def test_demand_ignores_books_hoarded_for_seed_points():
    read = popular.demand({"completions": 2524, "seeders": 409})
    hoarded = popular.demand({"completions": 2339, "seeders": 942})
    assert read == 2524
    assert hoarded < read / 4


@pytest.mark.parametrize(("name", "expected"), [
    ("Verity.Colleen.Hoover.2020.FR.[EPUB]-NOTAG", True),
    ("Offcampus.T2.The.Mistake.Elle.Kennedy.2016.FR.[EPUB]-NOTAG", True),
    ("Dungeon.Crawler.Carl.[T01.a.T04].FR.[EPUB]-NOTAG", False),
    ("Red.Rising.Pierce.Brown.[T01.T03].FR.[EPUB]-NOTAG", False),
    ("Un palais d'épines et de roses - Tome 1 à 5 -[FR]-[EPUB]-NOTAG", False),
    ("Campus drivers Tome 1 - Supermad", True),
    ("Harry.Potter.INTEGRALE.J.K.Rowling.FR.[EPUB]-NOTAG", False),
    ("Verity.Colleen.Hoover.2018.EN.[EPUB]-NOTAG", False),
])
def test_only_single_french_books_are_kept(name, expected):
    assert popular._wanted({"name": name}) is expected


# ── Noms de release et correspondance ─────────────────────

@pytest.mark.parametrize(("name", "expected"), [
    ("Le.diner.Freida.McFadden.2026.FRENCH.[EPUB]-NOTAG", "Le diner Freida McFadden"),
    ("Le.Boyfriend.2025.Freida.McFadden.French.[ePub]-NOTAG", "Le Boyfriend Freida McFadden"),
    ("Stephen.King.Ne.Jamais.Trembler.2026.FR.[ePub]-NOTAG", "Stephen King Ne Jamais Trembler"),
    ("1984.George.Orwell.2013.FR.[EPUB]-NOTAG", "1984 George Orwell"),
])
def test_clean_release(name, expected):
    assert metadata.clean_release(name) == expected


def test_match_prefers_the_right_book_of_a_series():
    name = "La.femme.de.menage.se.marie.Freida.McFadden.2025.FR.[EPUB]-NOTAG"
    right = metadata.match_score(name, {"trackName": "La femme de ménage se marie", "artistName": "Freida McFadden"})
    wrong = metadata.match_score(name, {"trackName": "La Femme de ménage", "artistName": "Freida McFadden"})
    assert right > wrong
    assert right >= 0.6


def test_match_rejects_other_author_and_other_volume():
    assert metadata.match_score("Verity.Colleen.Hoover.2020.FR.[EPUB]-N", {"trackName": "Verity", "artistName": "Jean Dupont"}) == 0
    assert metadata.match_score(
        "Offcampus.T2.The.Mistake.Elle.Kennedy.2016.FR.[EPUB]-N",
        {"trackName": "Off-campus - Tome 03", "artistName": "Elle Kennedy"},
    ) == 0


def test_match_finds_a_volume_sold_without_its_series_name():
    name = "Inspecteur.Stilwell.T02.L.Arbre.De.Fer.Michael.Connelly.2026.FR.[EPUB]-NOTAG"
    assert metadata.match_score(name, {"trackName": "L'Arbre de fer", "artistName": "Michael Connelly"}) == 1
    assert metadata.match_score(name, {"trackName": "Le Poète", "artistName": "Michael Connelly"}) < 0.6


def test_match_ignores_marketing_subtitle():
    assert metadata.match_score(
        "Le.Crime.Du.Paradis.Guillaume.Musso.2026.fr.[Epub]-NOTAG",
        {"trackName": "Le Crime du paradis - Nouveau roman 2026", "artistName": "Guillaume Musso"},
    ) == 1


def test_parse_details_reads_free_text_sheet():
    details = metadata.parse_details({
        "description": "<p><strong>Auteur : </strong> Freida McFadden<br><strong>ISBN : 978-2824624488</strong></p>"
                       f"<p>{'Un long résumé. ' * 20}</p><script>alert(1)</script>",
        "metadata": {"options": [{"slug": "genre-ebook", "values": [{"value": "Policier/Thriller"}]}]},
    })
    assert details["author"] == "Freida McFadden"
    assert details["isbn"] == "9782824624488"
    assert details["genres"] == ["Policier/Thriller"]
    assert details["synopsis"].startswith("Un long résumé.")
    assert "<" not in details["synopsis"]


def test_title_is_recovered_from_file_name():
    details = metadata.parse_details({
        "description": "<p>Auteur : Franck Thilliez</p>",
        "files": [{"path": ["L'autre moi - Franck Thilliez (2026).epub"]}],
    })
    assert details["title"] == "L'autre moi"


def test_fallback_title_drops_the_author():
    details = metadata.parse_details({"description": "<p>Auteur : Fred Vargas</p>"})
    assert metadata.fallback_title("Une.Unique.Lueur.Fred.Vargas.2026.FR.[EPUB]-N", details) == "Une Unique Lueur"


@pytest.mark.parametrize(("title", "expected"), [
    ("Le Crime du paradis - Nouveau roman 2026", "Le Crime du paradis"),
    ("Que la mort nous frôle : le nouveau polar de Michel Bussi, nouveauté thriller 2026", "Que la mort nous frôle"),
    ("Off-campus - Tome 02", "Off-campus - Tome 02"),
    ("Le Roman de la rose", "Le Roman de la rose"),
])
def test_tidy_title(title, expected):
    assert metadata.tidy_title(title) == expected


# ── Genres et bibliothèque ────────────────────────────────

def test_shelves_drop_generic_genres_when_a_precise_one_exists():
    assert popular.shelves(["Romans et littérature", "Policier et suspense"]) == ["polar"]
    assert popular.shelves(["Romans et littérature"]) == ["roman"]
    assert popular.shelves(["Romance"]) == ["romance"]


def test_owned_books_are_recognised_despite_different_spelling():
    profile = popular.Profile([
        owned("Le Crime du paradis", "Guillaume Musso"),
        owned("Le Chuchoteur", "Donato Carrisi"),
        owned("La Femme de ménage", "Freida McFadden"),
    ])
    assert profile.find("x", book("Le Crime du paradis - Nouveau roman 2026", "Guillaume Musso"))
    assert profile.find("Le.chuchoteur.Donato.Carrisi.2010.FR.[EPUB]-N", book("Autre", ""))
    assert not profile.find("x", book("La femme de ménage se marie", "Freida McFadden"))
    assert not profile.find("x", book("La Femme de ménage - Tome 2 : Les secrets", "Freida McFadden"))
    assert not profile.find("x", book("Le Chuchoteur", "Quelqu'un d'autre"))


def test_coauthors_are_counted_separately():
    profile = popular.Profile([owned("669", "Eric Giacometti & Jacques Ravenne"), owned("X", "Éric Giacometti")])
    assert profile.known_author({"author": "Éric Giacometti"})[0] == 2
    assert profile.known_author({"author": "Jacques Ravenne"})[0] == 1


# ── Classement ────────────────────────────────────────────

def test_rank_follows_library_tastes():
    library = [owned(f"Polar {i}", "Harlan Coben", genres=["Thriller"]) for i in range(5)]
    releases = {
        "a": release("Pratique", completions=4000),
        "b": release("Thriller", completions=2000),
        "c": release("Coben", completions=300),
        "d": release("Possede", completions=5000),
    }
    books = {
        "a": book("Cuisiner vite", "Chef Toque", ["Cuisine"]),
        "b": book("Nuit noire", "Autre Auteur", ["Policier"]),
        "c": book("Ne le dis à personne", "Harlan Coben", ["Policier"]),
        "d": book("Polar 1", "Harlan Coben", ["Policier"]),
    }
    lists = popular.rank(releases, books, popular.Profile(library), requested=set())

    assert [b["id"] for b in lists["for_you"]] == ["c", "b"]
    assert "5 livres de Harlan Coben" in lists["for_you"][0]["reason"]
    assert [b["id"] for b in lists["top"]] == ["d", "a", "b", "c"]
    assert lists["top"][0]["owned"] is True


def test_rank_merges_editions_and_hides_requested_books():
    library = [owned("X", "Y Z", genres=["Thriller"])]
    releases = {"a": release(completions=900), "b": release(completions=500)}
    same = book("Nuit noire", "Autre Auteur", ["Policier"], itunes_id=42)
    lists = popular.rank(releases, {"a": same, "b": same}, popular.Profile(library), requested={"b"})
    assert [(b["id"], b["owned"], b["requested"]) for b in lists["top"]] == [("a", False, "b")]
    assert lists["for_you"] == []


def test_suggestions_alternate_shelves():
    library = [owned("X", "Y Z", genres=["Thriller"]), owned("W", "Y Z", genres=["Romance"])]
    releases = {str(i): release(completions=1000 - i) for i in range(12)}
    books = {str(i): book(f"Titre numero {i}", f"Auteur {i}", ["Romance" if i == 11 else "Thriller"]) for i in range(12)}
    lists = popular.rank(releases, books, popular.Profile(library), requested=set())
    assert lists["for_you"][1]["shelf"] == "Romance"


def test_rank_limits_books_per_author():
    releases = {str(i): release(completions=1000 + i) for i in range(6)}
    books = {str(i): book(f"Titre numero {i}", "Freida McFadden", ["Thriller"]) for i in range(6)}
    lists = popular.rank(releases, books, popular.Profile([]), requested=set())
    assert len(lists["top"]) == popular.MAX_PER_AUTHOR_SHOWN


# ── API ───────────────────────────────────────────────────

@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "c411_api_key", "cle-secrete")
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    (tmp_path / "popular.json").write_text(json.dumps({
        "updated": 9e9, "releases": {"abc": release()}, "books": {"abc": book("Un Livre", "Jean Test")}, "library": [],
    }))

    async def nothing():
        return None

    monkeypatch.setattr(popular, "_run", nothing)
    with TestClient(main.app) as test_client:
        yield test_client


def _mock_qbit(hashes=()):
    respx.post(f"{settings.qbit_url}/api/v2/auth/login").mock(return_value=Response(204))
    respx.get(f"{settings.qbit_url}/api/v2/torrents/info").mock(return_value=Response(200, json=[{"hash": h} for h in hashes]))
    return respx.post(f"{settings.qbit_url}/api/v2/torrents/add").mock(return_value=Response(200, text="Ok."))


@respx.mock
def test_borrow_sends_torrent_file_without_logging_the_key(client, caplog):
    add = _mock_qbit()
    respx.get(f"{c411.BASE_URL}/api").mock(return_value=Response(200, content=b"d8:announce0:e"))
    with caplog.at_level("INFO"):
        assert client.post("/api/popular/abc/download").json() == {"success": True}
    assert b"d8:announce0:e" in add.calls.last.request.content
    assert b"huguette" in add.calls.last.request.content
    assert "c411.org" in caplog.text
    assert "cle-secrete" not in caplog.text


@respx.mock
def test_borrow_refuses_duplicates_and_unknown_books(client):
    add = _mock_qbit(["abc"])
    assert client.post("/api/popular/abc/download").status_code == 409
    assert client.post("/api/popular/inconnu/download").status_code == 404
    assert not add.called


@respx.mock
def test_popular_still_answers_without_qbittorrent(client):
    respx.post(f"{settings.qbit_url}/api/v2/auth/login").mock(return_value=Response(500))
    qbittorrent._authenticated = False
    data = client.get("/api/popular").json()
    assert [b["title"] for b in data["top"]] == ["Un Livre"]
    assert data["building"] is False
