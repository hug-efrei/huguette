"""Lecture de BookOrbit : livres en rayon et fichiers en attente au Book Dock."""
import logging
from urllib.parse import quote_plus

import httpx

from config import settings

logger = logging.getLogger("huguette.bookorbit")


def enabled() -> bool:
    return bool(settings.bookorbit_url and settings.bookorbit_user and settings.bookorbit_password)


def book_url(book: dict) -> str:
    """Page où le lecteur récupère le livre : Joseph, branché sur la même bibliothèque.

    Le lien passe par sa recherche : Joseph ne sait ouvrir /book/<id> que pour un
    livre affiché récemment dans une liste.
    """
    base = settings.library_url.rstrip("/")
    return f"{base}/?q={quote_plus(book['title'])}" if base else ""


async def get_state() -> tuple[list[dict], list[str]]:
    """Livres visibles par le compte de service, et fichiers que le Book Dock n'a pas encore rangés."""
    books: list[dict] = []
    async with httpx.AsyncClient(base_url=f"{settings.bookorbit_url}/api/v1", timeout=20.0) as client:
        login = await client.post(
            "/auth/login",
            json={"username": settings.bookorbit_user, "password": settings.bookorbit_password},
        )
        login.raise_for_status()
        try:
            libraries = await client.get("/libraries")
            libraries.raise_for_status()
            for library in libraries.json():
                page = 0
                while True:
                    resp = await client.post(
                        f"/libraries/{library['id']}/books",
                        json={"pagination": {"page": page, "size": 200}},
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    books += [_slim(b) for b in data["items"]]
                    page += 1
                    if not data["items"] or page * 200 >= data["total"]:
                        break
            docked = await _get_docked(client)
        finally:
            await client.post("/auth/logout")
    return books, docked


async def _get_docked(client: httpx.AsyncClient) -> list[str]:
    resp = await client.get("/book-dock/files", params={"limit": 100})
    if not resp.is_success:
        # Le suivi perd l'étape « à valider », mais la bibliothèque reste utilisable.
        logger.warning("Book Dock illisible (HTTP %s)", resp.status_code)
        return []
    return [f.get("fileName") or "" for f in resp.json()["items"]]


def _slim(book: dict) -> dict:
    return {
        "title": book.get("title") or "",
        "authors": book.get("authors") or [],
        "genres": book.get("genres") or [],
        "isbn": book.get("isbn13") or "",
    }
