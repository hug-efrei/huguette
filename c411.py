"""Client C411 : catalogue des livres triés par popularité et fichiers .torrent."""
import asyncio
import logging

import httpx

from config import settings

logger = logging.getLogger("huguette.c411")

BASE_URL = "https://c411.org"
CATEGORY_EBOOK = 2
SUBCATEGORY_BOOKS = 14
PAGE_SIZE = 100

_client: httpx.AsyncClient | None = None


def startup() -> None:
    global _client
    _client = httpx.AsyncClient(base_url=BASE_URL, timeout=httpx.Timeout(40.0, connect=5.0))


async def shutdown() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def _get(path: str, params: dict | None = None, attempts: int = 4) -> httpx.Response:
    """GET avec reprises : C411 renvoie par moments des réponses vides ou des 5xx."""
    if _client is None:
        raise RuntimeError("Client C411 non initialisé (lifespan manquant)")
    error: Exception | None = None
    for attempt in range(attempts):
        if attempt:
            await asyncio.sleep(2**attempt)
        try:
            resp = await _client.get(
                path, params=params, headers={"Authorization": f"Bearer {settings.c411_api_key}"}
            )
        except httpx.TransportError as exc:
            error = exc
            continue
        if resp.status_code == 429 or resp.status_code >= 500 or not resp.content:
            error = httpx.HTTPStatusError(f"HTTP {resp.status_code}", request=resp.request, response=resp)
            continue
        resp.raise_for_status()
        return resp
    # L'URL n'est volontairement pas reprise ici : elle peut contenir la clé API.
    raise RuntimeError(f"C411 injoignable ({type(error).__name__})")


async def list_books(page: int = 1, name: str = "") -> list[dict]:
    """Une page de livres, les plus téléchargés d'abord."""
    params = {
        "perPage": PAGE_SIZE,
        "page": page,
        "sortBy": "completions",
        "sortOrder": "desc",
        "category": CATEGORY_EBOOK,
        "subcat": SUBCATEGORY_BOOKS,
    }
    if name:
        params["name"] = name
    return (await _get("/api/torrents", params)).json().get("data", [])


async def get_details(info_hash: str) -> dict:
    return (await _get(f"/api/torrents/{info_hash}")).json()


async def get_torrent_file(info_hash: str) -> bytes:
    resp = await _get("/api", {"t": "get", "id": info_hash, "apikey": settings.c411_api_key}, attempts=3)
    if not resp.content.startswith(b"d"):  # un .torrent est un dictionnaire bencodé
        raise RuntimeError("C411 n'a pas renvoyé un fichier .torrent")
    return resp.content
