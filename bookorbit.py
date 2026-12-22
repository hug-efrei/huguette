"""Lecture de la bibliothèque BookOrbit, pour adapter les recommandations."""
import httpx

from config import settings


def enabled() -> bool:
    return bool(settings.bookorbit_url and settings.bookorbit_user and settings.bookorbit_password)


async def get_library() -> list[dict]:
    """Tous les livres visibles par le compte de service (session ouverte puis refermée)."""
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
        finally:
            await client.post("/auth/logout")
    return books


def _slim(book: dict) -> dict:
    return {
        "title": book.get("title") or "",
        "authors": book.get("authors") or [],
        "genres": book.get("genres") or [],
        "isbn": book.get("isbn13") or "",
    }
