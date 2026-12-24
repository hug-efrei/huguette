"""Suivi d'une demande, du téléchargement jusqu'à l'arrivée du livre en rayon."""
import json
import logging
import time
from pathlib import Path

import bookorbit
import popular
import search
from config import settings
from metadata import clean_release

logger = logging.getLogger("huguette.tracking")

ARRIVING = 2 * 3600        # au-delà, un livre absent de la bibliothèque n'est plus « en route »
REVIEW_AFTER = 600         # le Book Dock range un livre en 30 s ; au-delà, il attend une validation
LIBRARY_MAX_AGE = 8        # fraîcheur de la bibliothèque quand un livre est attendu
_ERRORS = {"error", "missingFiles", "unknown"}
_WAITING = {"metaDL", "forcedMetaDL", "queuedDL", "stalledDL", "checkingDL", "checkingResumeData", "allocating"}

_requests: dict[str, dict] = {}  # empreinte -> titre, auteur et couverture au moment de la demande


def _path() -> Path:
    return Path(settings.data_dir) / "requests.json"


def startup() -> None:
    global _requests
    try:
        _requests = json.loads(_path().read_text())
    except FileNotFoundError:
        _requests = {}
    except (OSError, ValueError):
        logger.warning("suivi des demandes illisible, il repart de zéro")
        _requests = {}


def remember(info_hash: str) -> None:
    """Garde la fiche du livre demandé : elle quittera un jour les caches de recherche."""
    book = search.get_book(info_hash)
    if not book:
        return
    _requests[info_hash] = {k: book.get(k) for k in ("title", "author", "isbn", "itunes_id")}
    try:
        _path().parent.mkdir(parents=True, exist_ok=True)
        tmp = _path().with_suffix(".tmp")
        tmp.write_text(json.dumps(_requests, ensure_ascii=False))
        tmp.replace(_path())
    except OSError as exc:
        # Le livre est déjà demandé : seul l'affichage du suivi sera moins complet.
        logger.warning("suivi des demandes non enregistré : %s", exc)


def _stage(torrent: dict, in_library: bool, now: float) -> str:
    if in_library:
        return "available"
    if torrent["state"] in _ERRORS:
        return "error"
    if torrent["progress"] < 1:
        return "requested" if torrent["state"] in _WAITING else "downloading"
    age = now - torrent["completed_on"]
    if popular.is_docked(torrent["name"]):
        return "review" if age > REVIEW_AFTER else "arriving"
    return "arriving" if age < ARRIVING else "downloaded"


def _describe(torrents: list[dict]) -> list[dict]:
    now = time.time()
    profile = popular.get_profile()
    described = []
    for torrent in torrents:
        book = _requests.get(torrent["hash"]) or search.get_book(torrent["hash"])
        # Un lot n'est pas « disponible » parce qu'un seul de ses livres est en rayon.
        bundle = popular.is_bundle(torrent["name"])
        owned = None if bundle else profile.find(torrent["name"], book)
        # Une nouvelle édition d'un livre déjà en rayon doit d'abord finir d'arriver.
        in_library = owned is not None and torrent["progress"] >= 1
        described.append({
            **torrent,
            "title": (book or owned or {}).get("title") or clean_release(torrent["name"]),
            "author": book["author"] if book else ", ".join(owned["authors"]) if owned else "",
            "cover": popular.cover_url(book) if book else None,
            "bundle": bundle,
            "age": int(now - (torrent["completed_on"] if torrent["progress"] >= 1 else torrent["added_on"])),
            "stage": _stage(torrent, in_library, now),
            "book_url": bookorbit.book_url(owned) if owned and in_library else "",
        })
    return described


async def follow(torrents: list[dict]) -> list[dict]:
    described = _describe(torrents)
    if any(t["stage"] in ("arriving", "review") for t in described):
        await popular.refresh_library_if_older(LIBRARY_MAX_AGE)
        described = _describe(torrents)
    return described
