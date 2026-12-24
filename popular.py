"""« Ce que nos clients préfèrent » : livres les plus demandés sur C411, triés selon la bibliothèque.

Une tâche de fond relève le classement C411, complète chaque livre (couverture,
résumé, note) et garde le tout sur disque. Les requêtes web ne lisent que ce cache.
"""
import asyncio
import json
import logging
import math
import re
import time
from collections import Counter
from pathlib import Path

import bookorbit
import c411
import metadata
from config import settings
from metadata import clean_release, squash, volume, without_series, words

logger = logging.getLogger("huguette.popular")

CATALOG_PAGES = 10          # 1000 livres les plus téléchargés
POOL_SIZE = 250             # livres du classement général que l'on habille
PER_AUTHOR = 6              # titres retenus par auteur déjà en bibliothèque
CATALOG_MAX_AGE = 24 * 3600
LIBRARY_MAX_AGE = 1800
RETRY_UNMATCHED = 14 * 86400  # nouvel essai pour un livre resté sans couverture
LIST_SIZE = 60
MAX_PER_AUTHOR_SHOWN = 3
SHELF_FATIGUE = 0.03

_releases: dict[str, dict] = {}   # info_hash -> release C411
_books: dict[str, dict] = {}      # info_hash -> métadonnées
_updated = 0.0
_library: list[dict] = []
_docked: list[str] = []           # fichiers en attente au Book Dock
_library_at = 0.0
_library_lock: asyncio.Lock | None = None
_task: asyncio.Task | None = None


def enabled() -> bool:
    return bool(settings.c411_api_key)


def _data_dir() -> Path:
    return Path(settings.data_dir)


def cover_url(book: dict) -> str | None:
    return f"/api/covers/{book['itunes_id']}.jpg" if book.get("itunes_id") else None


def cover_path(itunes_id: int) -> Path:
    return _data_dir() / "covers" / f"{itunes_id}.jpg"


# ── Popularité ────────────────────────────────────────────

def demand(release: dict) -> float:
    """Téléchargements, corrigés des comptes qui accumulent de petits fichiers pour les points de seed.

    Un livre vraiment lu garde environ 20 % de ses téléchargeurs en seed ; un livre
    « farmé » en garde 35 à 45 %. L'excédent est retiré, avec un facteur 4.
    """
    completions = release.get("completions") or 0
    excess = max(0.0, (release.get("seeders") or 0) - 0.2 * completions)
    return completions - 4 * excess


_FOREIGN = re.compile(r"[\s._-](?:EN|ENG|ENGLISH|VO|ES|SPANISH|DE|GERMAN|IT|ITALIAN)[\s._-]*\[", re.I)

# Une intégrale ou un pack enverrait des dizaines de livres d'un coup à la bibliothèque.
_BUNDLE = re.compile(r"INT[EÉ]GRALE|COLLECTION|\bPACK\b|T\d+[\s._]*(?:[aà-]|T)[\s._]*T?\d+|TOMES?[\s._]*\d+[\s._]*[aà][\s._]*\d+", re.I)


def is_foreign(name: str) -> bool:
    return bool(_FOREIGN.search(name))


def is_bundle(name: str) -> bool:
    return bool(_BUNDLE.search(name))


def _wanted(raw: dict) -> bool:
    return not is_foreign(raw["name"]) and not is_bundle(raw["name"])


def _slim_release(raw: dict) -> dict:
    return {
        "name": raw["name"],
        "size": raw.get("size") or 0,
        "seeders": raw.get("seeders") or 0,
        "completions": raw.get("completions") or 0,
        "demand": round(demand(raw)),
    }


# ── Genres ────────────────────────────────────────────────

# Rayons communs aux vocabulaires d'Apple, de C411 et de BookOrbit. Ordre = priorité d'affichage.
SHELVES = {
    "romantasy": ("Romantasy", r"romantasy|fantasy romance|fae"),
    "polar": ("Polar & thriller", r"polic\w*|thrillers?|crime|myster\w+|suspense|affaires criminelles|detective"),
    "horreur": ("Horreur", r"horror|horreur|epouvante"),
    # Apple range ces deux genres ensemble : impossible de les distinguer.
    "sf": ("SF & fantasy", r"science fiction|sf|sci fi|dystopi\w+|fantasy|fantastique"),
    "romance": ("Romance", r"romance\w*|new adult|sentimental"),
    "historique": ("Roman historique", r"historical fiction|romans? historiques?|fiction historique"),
    "ado": ("Jeunesse & ado", r"young adult|young adults|jeunes adultes|juvenile fiction|jeunesse|enfants"),
    "bd": ("BD & manga", r"manga|comics?|graphic novels?|bande dessinee|bd"),
    "roman": ("Roman", r"romans?|literary|litteraire|litterature|literature|classics?|novels?|contemporary|fiction"),
    "essai": ("Essais & documents", r"essais?|politique|sciences sociales|biograph\w+|histoire|philosophie|nonfiction|documents"),
    "pratique": ("Vie pratique", r"cuisine|sante|developpement personnel|informatique|business|entreprise|loisirs|sport|guides?"),
}
_SHELF_PATTERNS = {key: re.compile(rf"\b(?:{pattern})\b") for key, (_, pattern) in SHELVES.items()}
_FICTION = ("romantasy", "polar", "horreur", "sf", "romance", "historique", "ado", "bd")


def shelves(genres: list[str]) -> list[str]:
    found = set()
    for genre in genres:
        text = " ".join(words(genre))
        found |= {key for key, pattern in _SHELF_PATTERNS.items() if pattern.search(text)}
    # « Roman » et « essai » sont ajoutés presque partout par Apple : ils ne
    # comptent que si aucun genre de fiction précis n'est connu.
    if found & set(_FICTION):
        found -= {"roman", "essai", "pratique"}
    return [key for key in SHELVES if key in found]


# ── Bibliothèque ──────────────────────────────────────────

def split_authors(names: list[str]) -> list[str]:
    result = []
    for name in names:
        name = re.sub(r"\([^)]*\)?|\)", " ", name)
        result += [" ".join(p.split(".")).strip() for p in re.split(r"\s*[&;,/]\s*|\s+et\s+|\s+and\s+", name)]
    return [" ".join(n.split()) for n in result if len(squash(n)) > 3]


def author_key(name: str) -> str:
    return "".join(sorted(words(name)))


def title_keys(title: str) -> set[str]:
    """Formes sous lesquelles un même titre peut apparaître, avec ou sans sous-titre."""
    parts = [p for p in re.split(r"\s+[-–]\s+|\s*:\s*|\s*[(),]\s*", title) if squash(p)]
    keys = {squash(title)}
    if volume(title) is None:
        keys.add(squash(parts[0]) if parts else "")
    elif len(parts) > 1 and volume(parts[-1]) is None:
        keys.add(squash(parts[-1]))  # « Série - Tome 2 : Titre »
    return keys - {""}


class Profile:
    """Ce que la bibliothèque dit des goûts de ses lecteurs."""

    def __init__(self, library: list[dict]):
        self.size = len(library)
        self.library = library
        self.isbns = {b["isbn"]: b for b in library if b["isbn"]}
        self.titles: dict[str, dict[str, dict]] = {}
        self.releases: dict[str, dict] = {}
        self.author_names: dict[str, str] = {}
        self.authors: Counter[str] = Counter()
        shelf_counts: Counter[str] = Counter()
        for book in library:
            names = split_authors(book["authors"])
            keys = {author_key(n) for n in names}
            self.authors.update(keys)
            for name in names:
                self.author_names.setdefault(author_key(name), name)
                self.releases[squash(book["title"]) + squash(name)] = book
                self.releases[squash(name) + squash(book["title"])] = book
            for key in title_keys(book["title"]):
                self.titles.setdefault(key, {}).update(dict.fromkeys(keys, book))
            found = shelves(book["genres"])
            for shelf in found:
                shelf_counts[shelf] += 1 / len(found)
        top = max(shelf_counts.values(), default=1)
        self.affinity = {shelf: count / top for shelf, count in shelf_counts.items()}

    def find(self, release_name: str, book: dict | None = None) -> dict | None:
        """Le livre de la bibliothèque qui correspond à une release, avec ou sans fiche."""
        if book:
            if book.get("isbn") in self.isbns:
                return self.isbns[book["isbn"]]
            for key in title_keys(book["title"]):
                same_title = self.titles.get(key, {})
                for author in split_authors([book["author"]]):
                    if author_key(author) in same_title:
                        return same_title[author_key(author)]
        clean = clean_release(release_name)
        return self.releases.get(squash(clean)) or self._find_by_words(clean)

    def _find_by_words(self, release: str) -> dict | None:
        """Titre et auteur présents dans le nom de la release, dans n'importe quel ordre."""
        present = words(release)
        best, best_size = None, 0
        for book in self.library:
            authors = [words(n) for n in split_authors(book["authors"])]
            if not any(a and set(a) <= set(present) for a in authors):
                continue
            by_author = {w for a in authors for w in a}
            title = {w for w in words(metadata.without_subtitle(book["title"])) if len(w) > 2} - by_author
            # Avec puis sans la série : « Dungeon Crawler Carl, tome 5 - La Mascarade du boucher ».
            subjects = [{w for w in words(text) if len(w) > 2} - by_author for text in (release, without_series(release))]
            # La moitié du nom au moins doit venir du titre : « Le Jeu » n'est pas « La Fin du jeu ».
            if len(title) <= best_size or not any(title <= s and len(title) * 2 > len(s) for s in subjects):
                continue
            if volume(release) != volume(book["title"]) and None not in (volume(release), volume(book["title"])):
                continue
            best, best_size = book, len(title)
        return best

    def known_author(self, book: dict) -> tuple[int, str]:
        """Nombre de livres possédés de cet auteur, et son nom."""
        found = [(self.authors[author_key(n)], n) for n in split_authors([book["author"]])]
        return max(found, default=(0, ""))


# ── Classements ───────────────────────────────────────────

def _limit_authors(items: list[dict]) -> list[dict]:
    seen: Counter[str] = Counter()
    kept = []
    for item in items:
        key = author_key(item["author"]) or item["id"]
        seen[key] += 1
        if seen[key] <= MAX_PER_AUTHOR_SHOWN:
            kept.append(item)
    return kept[:LIST_SIZE]


def _vary_shelves(suggestions: list[tuple[float, dict]]) -> list[dict]:
    """Chaque livre d'un même rayon pèse un peu moins que le précédent, pour alterner les genres."""
    by_shelf: dict[str, list[tuple[float, dict]]] = {}
    for score, item in sorted(suggestions, key=lambda pair: -pair[0]):
        by_shelf.setdefault(item["shelf"], []).append((score, item))
    spread = [
        (score - SHELF_FATIGUE * position, item)
        for rows in by_shelf.values()
        for position, (score, item) in enumerate(rows)
    ]
    return [item for _, item in sorted(spread, key=lambda pair: -pair[0])]


def rank(releases: dict[str, dict], books: dict[str, dict], profile: Profile, requested: set[str]) -> dict:
    """Construit les deux listes de l'onglet : « pour vous » et « les plus demandés »."""
    items: dict[str, dict] = {}
    for info_hash, release in sorted(releases.items(), key=lambda kv: -kv[1]["demand"]):
        book = books.get(info_hash)
        if not book:
            continue
        # Plusieurs éditions du même livre : seule la plus demandée est gardée.
        same = str(book.get("itunes_id") or min(title_keys(book["title"]), default="") + author_key(book["author"]))
        if same in items:
            if info_hash in requested:
                items[same]["requested"] = items[same]["requested"] or info_hash
            continue
        found = shelves(book["genres"])
        on_shelf = profile.find(release["name"], book)
        items[same] = {
            "id": info_hash,
            "title": book["title"],
            "author": book["author"],
            "synopsis": book["synopsis"],
            "shelf": SHELVES[found[0]][0] if found else "",
            "shelves": [SHELVES[key][0] for key in found],
            "rating": book.get("rating"),
            "rating_count": book.get("rating_count", 0),
            "year": book.get("year"),
            "cover": cover_url(book),
            "size": release["size"],
            "release": release["name"],
            "readers": release["completions"],
            "demand": release["demand"],
            "owned": on_shelf is not None,
            "requested": info_hash if info_hash in requested else "",  # édition à suivre
            "book_url": bookorbit.book_url(on_shelf) if on_shelf else "",
            "reason": "",
            "_shelves": found,
        }

    everything = list(items.values())
    highest = math.log1p(max((i["demand"] for i in everything), default=1))
    suggestions = []
    for item in everything:
        count, name = profile.known_author(item)
        affinity, shelf = max(((profile.affinity.get(s, 0), s) for s in item.pop("_shelves")), default=(0, ""))
        if item["owned"] or item["requested"]:
            continue
        popularity = math.log1p(max(item["demand"], 0)) / highest
        if count:
            item["reason"] = f"Vous avez déjà {count} livre{'s' if count > 1 else ''} de {name}"
            score = popularity + 0.6 * affinity + 0.3 + 0.1 * min(count, 3)
        elif affinity >= 0.15:
            item["reason"] = f"Dans votre rayon {SHELVES[shelf][0]}"
            score = popularity + 0.6 * affinity
        else:
            continue
        suggestions.append((score, item))
    return {
        "for_you": _limit_authors(_vary_shelves(suggestions)),
        "top": _limit_authors([i for i in everything if i["demand"] > 0]),
    }


async def get_lists(requested: set[str]) -> dict:
    pending = sum(1 for h in _releases if h not in _books)
    return {
        **rank(_releases, _books, Profile(_library), requested),
        "library_size": len(_library),
        "building": pending > 0 or not _updated,
        "done": len(_releases) - pending,
        "total": len(_releases),
    }


def has_release(info_hash: str) -> bool:
    return info_hash in _releases


def get_book(info_hash: str) -> dict | None:
    return _books.get(info_hash)


def get_profile() -> Profile:
    return Profile(_library)


def is_docked(release_name: str) -> bool:
    """Le fichier attend-il encore dans le Book Dock ?"""
    wanted = squash(clean_release(release_name))
    return any(squash(clean_release(name)) == wanted for name in _docked)


# ── Tâche de fond ─────────────────────────────────────────

def _load() -> None:
    global _releases, _books, _updated, _library
    try:
        state = json.loads((_data_dir() / "popular.json").read_text())
    except FileNotFoundError:
        return
    except (OSError, ValueError):
        logger.warning("cache des livres populaires illisible, il sera reconstruit")
        return
    _releases, _books = state["releases"], state["books"]
    _updated, _library = state["updated"], state["library"]


def _save() -> None:
    path = _data_dir() / "popular.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(
        {"updated": _updated, "releases": _releases, "books": _books, "library": _library}, ensure_ascii=False
    ))
    tmp.replace(path)


async def _refresh_library() -> None:
    global _library, _docked, _library_at
    # Noté avant l'appel : une panne de BookOrbit ne doit pas relancer un essai à chaque requête.
    _library_at = time.time()
    if bookorbit.enabled():
        _library, _docked = await bookorbit.get_state()


async def refresh_library_if_older(max_age: float) -> None:
    """Relecture à la demande, quand un livre vient d'arriver."""
    assert _library_lock is not None, "Bibliothèque non initialisée (lifespan manquant)"
    async with _library_lock:
        if time.time() - _library_at > max_age:
            try:
                await _refresh_library()
            except Exception as exc:
                logger.warning("bibliothèque BookOrbit illisible : %s", type(exc).__name__)


async def _refresh_catalog() -> None:
    """Relève les livres les plus téléchargés, puis ceux des auteurs de la bibliothèque."""
    global _releases, _updated
    found: dict[str, dict] = {}

    for page in range(1, CATALOG_PAGES + 1):
        for raw in await c411.list_books(page):
            if _wanted(raw):
                found[raw["infoHash"]] = _slim_release(raw)
        await asyncio.sleep(1)
    best = sorted(found.items(), key=lambda kv: -kv[1]["demand"])[:POOL_SIZE]
    pool = dict(best)

    for name in Profile(_library).author_names.values():
        # Un prénom seul ou un pseudonyme d'un mot ramènerait n'importe quoi.
        if len(words(name)) < 2:
            continue
        rows = [r for r in await c411.list_books(name=" ".join(words(name))) if _wanted(r)]
        rows.sort(key=lambda r: -(r.get("completions") or 0))
        for raw in rows[:PER_AUTHOR]:
            pool.setdefault(raw["infoHash"], _slim_release(raw))
        await asyncio.sleep(1)

    _releases = pool
    for info_hash in [h for h in _books if h not in pool]:
        del _books[info_hash]
    _updated = time.time()
    _save()
    logger.info("classement C411 relevé : %d livres", len(pool))


async def _describe(info_hash: str, release: dict) -> dict:
    details = metadata.parse_details(await c411.get_details(info_hash))
    book = await metadata.find_book(release["name"], details)
    if book:
        path = cover_path(book["itunes_id"])
        if not path.exists():
            path.write_bytes(await metadata.download_cover(book["artwork"]))
        book["synopsis"] = book["synopsis"] or details["synopsis"]
        book["genres"] = book["genres"] + details["genres"]
        book["isbn"] = book["isbn"] or details["isbn"]
    else:
        book = {**details, "title": metadata.fallback_title(release["name"], details)}
    book["checked"] = time.time()
    return book


async def _describe_missing() -> None:
    now = time.time()
    todo = [
        h for h, r in sorted(_releases.items(), key=lambda kv: -kv[1]["demand"])
        if h not in _books or (not _books[h].get("itunes_id") and now - _books[h]["checked"] > RETRY_UNMATCHED)
    ]
    failures = 0
    for index, info_hash in enumerate(todo, 1):
        try:
            _books[info_hash] = await _describe(info_hash, _releases[info_hash])
            failures = 0
        except Exception as exc:
            failures += 1
            logger.warning("métadonnées indisponibles pour %s : %s", _releases[info_hash]["name"], exc)
            if failures >= 5:
                break  # source en panne : on reprendra au prochain passage
        if index % 10 == 0:
            _save()
    if todo:
        _save()
        logger.info("métadonnées complétées pour %d livres", len(todo))


async def _run() -> None:
    while True:
        for label, due, step in (
            ("bibliothèque", time.time() - _library_at > LIBRARY_MAX_AGE, _refresh_library),
            ("classement", enabled() and time.time() - _updated > CATALOG_MAX_AGE, _refresh_catalog),
            ("métadonnées", enabled(), _describe_missing),
        ):
            if not due:
                continue
            try:
                await step()
            except Exception as exc:
                logger.warning("livres populaires, étape « %s » en échec : %s", label, exc)
        await asyncio.sleep(600)


def startup() -> None:
    global _task, _library_lock
    _library_lock = asyncio.Lock()
    if not enabled() and not bookorbit.enabled():
        return
    (_data_dir() / "covers").mkdir(parents=True, exist_ok=True)
    _load()
    _task = asyncio.create_task(_run())


async def shutdown() -> None:
    global _task
    if _task is not None:
        _task.cancel()
        await asyncio.gather(_task, return_exceptions=True)
        _task = None
