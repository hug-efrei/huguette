"""Métadonnées des livres : fiche C411 pour l'identité, Apple Books pour l'habillage."""
import asyncio
import html
import logging
import re
import time
import unicodedata

import httpx

logger = logging.getLogger("huguette.metadata")

ITUNES_URL = "https://itunes.apple.com"
ITUNES_DELAY = 3.2  # l'API publique tolère environ 20 requêtes par minute

_client: httpx.AsyncClient | None = None
_turn: asyncio.Lock | None = None
_last_call = 0.0


def startup() -> None:
    global _client, _turn
    _turn = asyncio.Lock()
    _client = httpx.AsyncClient(timeout=20.0)


async def shutdown() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


# ── Normalisation ─────────────────────────────────────────

def words(text: str) -> list[str]:
    """Mots en minuscules, sans accents ni ponctuation."""
    text = text.replace("œ", "oe").replace("Œ", "oe").replace("æ", "ae")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", text)


def squash(text: str) -> str:
    return "".join(words(text))


_TAGS = re.compile(r"\[[^\]]*\]|\((?:epub|pdf)[^)]*\)|\.(?:epub|pdf)\b", re.I)
_TAIL = re.compile(r"[\s._-]+(?:TRUEFRENCH|FRENCH|VFF|VF|FR|MULTI)(?=[\s._\-\[]|$).*$", re.I)
_YEAR = re.compile(r"\b(1[5-9]\d\d|20\d\d)\b")
_VOLUME = re.compile(r"\b(?:t|tome|vol|volume|livre)[\s.]*0*(\d{1,3})\b", re.I)


def clean_release(name: str) -> str:
    """« Le.diner.Freida.McFadden.2026.FRENCH.[EPUB]-NOTAG » → « Le diner Freida McFadden »."""
    text = _TAIL.sub("", _TAGS.sub(" ", name)).replace(".", " ").replace("_", " ")
    first, *rest = text.split() or [""]  # un titre peut être une année : « 1984 »
    return " ".join([first, *_YEAR.sub(" ", " ".join(rest)).split()])


def volume(text: str) -> int | None:
    found = _VOLUME.search(text.replace(".", " "))
    return int(found.group(1)) if found else None


def without_series(title: str) -> str:
    """« Adamsberg T11 Une Unique Lueur » → « Une Unique Lueur » (inchangé sans numéro de tome)."""
    found = _VOLUME.search(title)
    rest = title[found.end():].strip(" -:.") if found else ""
    return rest if len(words(rest)) > 1 else title


def without_subtitle(title: str) -> str:
    return re.split(r"\s[-–:]\s|\s?:\s|\(", title)[0].strip() or title


# ── Fiche C411 ────────────────────────────────────────────

def html_to_text(raw: str) -> str:
    raw = re.sub(r"<br\s*/?>|</p>|</h\d>|</li>|</div>", "\n", raw or "", flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "", raw)).replace("\xa0", " ")
    return re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t]+", " ", text)).strip()


def _title_from_file(files: list[dict], author: str) -> str:
    """Le nom du fichier garde les accents et apostrophes que la release a perdus."""
    if len(files) != 1 or not files[0].get("path"):
        return ""
    name = re.sub(r"\.\w{3,4}$", "", files[0]["path"][-1])
    if name.count(" ") < name.count("."):  # simple copie du nom de release
        return ""
    known = sorted(words(author))
    parts = [p.strip(" -") for p in re.split(r"\s+-\s+", _YEAR.sub("", re.sub(r"\([^)]*\)|\[[^\]]*\]", "", name)))]
    parts = [p for p in parts if p and sorted(words(p)) != known]
    return " - ".join(parts)


def _strip_author(title: str, author: str) -> str:
    count = len(words(author))
    tokens = title.split()
    if count and len(tokens) > count and sorted(words(" ".join(tokens[-count:]))) == sorted(words(author)):
        return " ".join(tokens[:-count])
    return title


_MARKETING = re.compile(r"\b(?:nouveau|nouvelle|nouveaut\w+|best-?sellers?|roman|polar|thriller|prix|rentr\w+|par l'aut\w+)\b|[\"«“]", re.I)


def tidy_title(title: str) -> str:
    """Retire les accroches commerciales : « Ruptures - Nouveau roman 2026 » → « Ruptures »."""
    parts = re.split(r"(\s+[-–:]\s+|\s*:\s+)", title)
    while len(parts) > 2 and _MARKETING.search(parts[-1]):
        parts = parts[:-2]
    return "".join(parts).strip()


def fallback_title(release: str, details: dict) -> str:
    return details["title"] or _strip_author(clean_release(release), details["author"])


def parse_details(details: dict) -> dict:
    """Extrait ce que la fiche C411 dit du livre (texte libre rempli par l'uploader)."""
    text = html_to_text(details.get("description", ""))

    def field(label: str) -> str:
        found = re.search(rf"^\W*{label}\s*:\s*(.+)$", text, re.I | re.M)
        return re.sub(r"(?<=[a-zà-ÿ])\.(?=[A-ZÀ-Ý])", " ", found.group(1)).strip() if found else ""

    isbn = re.search(r"97[89](?:[\s-]?\d){10}", text)
    paragraphs = [p.strip() for p in text.split("\n") if len(p.strip()) > 120]
    author = field(r"auteure?(?:\(?s\)?)?")
    options = (details.get("metadata") or {}).get("options") or []
    genres = [v["value"] for o in options if o.get("slug") == "genre-ebook" for v in o.get("values", [])]
    return {
        "title": field(r"titre") or _title_from_file(details.get("files") or [], author),
        "author": author,
        "isbn": re.sub(r"\D", "", isbn.group(0)) if isbn else "",
        "synopsis": "\n\n".join(paragraphs)[:3000],
        "genres": genres,
    }


# ── Apple Books ───────────────────────────────────────────

def match_score(release: str, item: dict) -> float:
    """Ressemblance entre une release et une fiche Apple Books (0 = autre livre)."""
    clean = clean_release(release)
    haystack = squash(clean)
    author_words = [w for w in words(item.get("artistName", "")) if len(w) > 2]
    if not author_words or not any(w in haystack for w in author_words[-1:]):
        return 0.0

    full_title = item.get("trackName", "")
    wanted, found = volume(clean), volume(full_title)
    if wanted and found and wanted != found:
        return 0.0

    author = squash(item.get("artistName", ""))
    targets = []
    for text in {clean, without_series(clean)}:
        own = [w for w in words(text) if w not in author and w != "tome"]
        targets.append({w for w in own if len(w) > 2} or set(own))
    best = 0.0
    # Apple ajoute souvent un sous-titre commercial (« … - Nouveau roman 2026 »).
    for title in {full_title, without_subtitle(full_title)}:
        title_words = [w for w in words(title) if len(w) > 2 and w != "tome"] or words(title)
        if not title_words:
            continue
        precision = sum(w in haystack for w in title_words) / len(title_words)
        squashed = squash(title)
        recall = max(sum(w in squashed or squashed in w for w in t) / len(t) if t else 0.0 for t in targets)
        best = max(best, 2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    return best


async def _wait_turn() -> None:
    """Espace les appels de toute l'application : recherches des lecteurs et tâche de fond."""
    global _last_call
    assert _turn is not None, "Client métadonnées non initialisé (lifespan manquant)"
    async with _turn:
        await asyncio.sleep(max(0.0, _last_call + ITUNES_DELAY - time.monotonic()))
        _last_call = time.monotonic()


async def _itunes(path: str, params: dict, patient: bool = True) -> list[dict]:
    if _client is None:
        raise RuntimeError("Client métadonnées non initialisé (lifespan manquant)")
    for wait in (0, 60, 120) if patient else (0,):
        await asyncio.sleep(wait)
        await _wait_turn()
        resp = await _client.get(f"{ITUNES_URL}{path}", params={**params, "country": "fr"})
        if resp.status_code not in (403, 429):
            resp.raise_for_status()
            return [r for r in resp.json().get("results", []) if r.get("kind") == "ebook"]
    raise RuntimeError("Apple Books limite les requêtes")


async def search_catalog(query: str) -> list[dict]:
    """Fiches Apple Books pour une recherche de lecteur : un seul appel habille la plupart des résultats."""
    return await _itunes("/search", {"term": query, "media": "ebook", "entity": "ebook", "limit": 100}, patient=False)


def pick_book(release: str, items: list[dict]) -> dict | None:
    best = max(items, key=lambda i: match_score(release, i), default=None)
    return _from_itunes(best) if best and match_score(release, best) >= 0.6 else None


async def find_book(release: str, details: dict, patient: bool = True) -> dict | None:
    """Cherche la fiche Apple Books d'une release : ISBN d'abord, puis titre et auteur."""
    if details["isbn"]:
        items = await _itunes("/lookup", {"isbn": details["isbn"]}, patient)
        if items and match_score(release, items[0]) > 0.3:
            return _from_itunes(items[0])

    queries = []
    if details["title"] and details["author"]:
        queries.append(f"{details['title']} {details['author']}")
    queries += [without_series(clean_release(release)), clean_release(release)]
    for query in dict.fromkeys(queries):
        items = await _itunes("/search", {"term": query, "media": "ebook", "entity": "ebook", "limit": 8}, patient)
        if book := pick_book(release, items):
            return book
    return None


def _from_itunes(item: dict) -> dict:
    artwork = item.get("artworkUrl100", "")
    isbn = re.search(r"97[89]\d{10}", artwork)  # présent dans le nom de fichier des éditeurs
    return {
        "itunes_id": item["trackId"],
        "title": tidy_title(item["trackName"]),
        "author": item["artistName"],
        "synopsis": html_to_text(item.get("description", "")),
        "genres": [g for g in item.get("genres", []) if g != "Livres"],
        "rating": item.get("averageUserRating"),
        "rating_count": item.get("userRatingCount") or 0,
        "year": int(item["releaseDate"][:4]) if item.get("releaseDate") else None,
        "isbn": isbn.group(0) if isbn else "",
        "artwork": artwork.replace("100x100bb", "480x720bb"),
    }


async def download_cover(url: str) -> bytes:
    if _client is None:
        raise RuntimeError("Client métadonnées non initialisé (lifespan manquant)")
    resp = await _client.get(url)
    resp.raise_for_status()
    if not resp.headers.get("content-type", "").startswith("image/"):
        raise RuntimeError("La couverture n'est pas une image")
    return resp.content
