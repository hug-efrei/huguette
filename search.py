"""Recherche des lecteurs : éditions regroupées par livre, avec couverture, résumé et présence en rayon."""
import asyncio
import logging
from collections import OrderedDict

import bookorbit
import c411
import metadata
import popular
import prowlarr
from config import settings
from metadata import clean_release, words

logger = logging.getLogger("huguette.search")

CATALOG_TIMEOUT = 8.0
_MAX_REMEMBERED = 1000

_results: OrderedDict[str, dict] = OrderedDict()  # identifiant -> résultat Prowlarr
_books: OrderedDict[str, dict] = OrderedDict()    # identifiant -> fiche trouvée


def _remember(cache: OrderedDict[str, dict], key: str, value: dict) -> None:
    cache[key] = value
    cache.move_to_end(key)
    while len(cache) > _MAX_REMEMBERED:
        cache.popitem(last=False)


def get_book(result_id: str) -> dict | None:
    return popular.get_book(result_id) or _books.get(result_id)


def get_artwork(itunes_id: int) -> str | None:
    """Adresse de la couverture, pour les seules fiches déjà rencontrées par Huguette."""
    return next((b["artwork"] for b in _books.values() if b.get("itunes_id") == itunes_id), None)


async def _catalog(query: str) -> list[dict]:
    try:
        return await asyncio.wait_for(metadata.search_catalog(query), CATALOG_TIMEOUT)
    except Exception as exc:
        # Sans Apple Books, la recherche fonctionne, simplement sans habillage.
        logger.warning("Apple Books indisponible pour la recherche : %s", type(exc).__name__)
        return []


def _release_key(name: str) -> str:
    """Même livre malgré l'ordre « auteur titre » ou « titre auteur »."""
    return "".join(sorted(words(clean_release(name))))


def _matchable(name: str) -> bool:
    return not popular.is_bundle(name)


def _view(result_id: str, name: str, profile: popular.Profile) -> dict:
    """Ce qui décrit le livre lui-même, quelle que soit l'édition."""
    book = get_book(result_id)
    found = popular.shelves(book["genres"]) if book else []
    owned = profile.find(name, book) if _matchable(name) else None
    return {
        "key": f"apple-{book['itunes_id']}" if book and book.get("itunes_id") else _release_key(name),
        "title": book["title"] if book else clean_release(name),
        "author": book["author"] if book else "",
        "synopsis": book["synopsis"] if book else "",
        "shelf": popular.SHELVES[found[0]][0] if found else "",
        "rating": book.get("rating") if book else None,
        "rating_count": book.get("rating_count", 0) if book else 0,
        "year": book.get("year") if book else None,
        "cover": popular.cover_url(book) if book else None,
        "owned": owned is not None,
        "book_url": bookorbit.book_url(owned) if owned else "",
        # Une fiche peut encore être cherchée pour ce livre.
        "incomplete": book is None and _matchable(name) and bool(settings.c411_api_key),
    }


async def search(query: str, requested: set[str]) -> list[dict]:
    results, items = await asyncio.gather(prowlarr.search_books(query), _catalog(query))
    profile = popular.get_profile()

    by_release: dict[str, dict] = {}
    for result in results:
        _remember(_results, result["guid"], result)
        if not _matchable(result["title"]):
            continue
        book = get_book(result["guid"]) or metadata.pick_book(result["title"], items)
        if book:
            by_release.setdefault(_release_key(result["title"]), book)
    for result in results:
        book = by_release.get(_release_key(result["title"]))
        if book and not get_book(result["guid"]):
            _remember(_books, result["guid"], book)

    groups: dict[str, dict] = {}
    for result in results:
        view = _view(result["guid"], result["title"], profile)
        group = groups.setdefault(view["key"], {**view, "editions": []})
        group["owned"] = group["owned"] or view["owned"]
        group["book_url"] = group["book_url"] or view["book_url"]
        group["editions"].append({
            "id": result["guid"],
            "release": result["title"],
            "size": result["size"],
            "seeders": result["seeders"],
            "pub_year": result["pub_year"],
            "requested": result["guid"] in requested,
            "bundle": popular.is_bundle(result["title"]),
            "foreign": popular.is_foreign(result["title"]),
        })
    for group in groups.values():
        # Édition proposée d'office : en français, puis la mieux partagée.
        group["editions"].sort(key=lambda e: (e["foreign"], -e["seeders"]))
    return list(groups.values())


async def describe(result_id: str) -> dict | None:
    """Complète un résultat resté sans fiche, à partir de sa page C411 puis d'Apple Books."""
    result = _results.get(result_id)
    if result is None:
        return None
    name = result["title"]
    if get_book(result_id) is None and _matchable(name) and settings.c411_api_key and result["indexer"] == "C411":
        details = metadata.parse_details(await c411.get_details(result_id))
        book = await metadata.find_book(name, details, patient=False)
        if book:
            book["synopsis"] = book["synopsis"] or details["synopsis"]
            book["genres"] = book["genres"] + details["genres"]
        else:
            book = {**details, "title": metadata.fallback_title(name, details)}
        _remember(_books, result_id, book)
    return {**_view(result_id, name, popular.get_profile()), "incomplete": False}
