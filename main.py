import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

import c411
import metadata
import popular
import prowlarr
import qbittorrent
import search
import tracking
from config import settings
from prowlarr import ping as ping_prowlarr
from qbittorrent import add_torrent, add_torrent_file, get_all_hashes, get_torrents
from qbittorrent import ping as ping_qbit

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("huguette")


class _HideApiKey(logging.Filter):
    """C411 exige sa clé dans l'URL de téléchargement : elle ne doit pas finir dans les logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        if settings.c411_api_key:
            record.msg, record.args = record.getMessage().replace(settings.c411_api_key, "***"), ()
        return True


logging.getLogger("httpx").addFilter(_HideApiKey())

limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    prowlarr.startup()
    qbittorrent.startup()
    c411.startup()
    metadata.startup()
    popular.startup()
    tracking.startup()
    yield
    await popular.shutdown()
    await metadata.shutdown()
    await c411.shutdown()
    await prowlarr.shutdown()
    await qbittorrent.shutdown()


app = FastAPI(title="Huguette", version="1.0.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


async def _requested_hashes() -> set[str]:
    try:
        return await get_all_hashes()
    except Exception:
        # Sans qBittorrent, on perd seulement le repère « déjà demandé ».
        logger.warning("qBittorrent injoignable, livres déjà demandés non signalés")
        return set()


class DownloadRequest(BaseModel):
    guid: str
    title: str = ""


@app.get("/api/search")
@limiter.limit("10/minute")
async def api_search(request: Request, q: str):
    if not q.strip():
        raise HTTPException(status_code=400, detail="Requête vide")
    try:
        results = await search.search(q.strip(), await _requested_hashes())
        return {"results": results, "count": len(results)}
    except Exception:
        logger.exception("Erreur recherche Prowlarr")
        raise HTTPException(status_code=502, detail="Prowlarr indisponible")


@app.get("/api/search/{result_id}")
@limiter.limit("60/minute")
async def api_search_details(request: Request, result_id: str):
    """Fiche d'un résultat que la recherche n'a pas su habiller."""
    try:
        details = await search.describe(result_id)
    except Exception as exc:
        logger.warning("fiche indisponible : %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Fiche indisponible pour le moment")
    if details is None:
        raise HTTPException(status_code=404, detail="Résultat expiré, relancez la recherche")
    return details


@app.post("/api/download")
async def api_download(req: DownloadRequest):
    link = prowlarr.get_download_link(req.guid)
    if link is None:
        raise HTTPException(
            status_code=404,
            detail="Résultat de recherche introuvable ou expiré, relancez la recherche",
        )
    try:
        if req.guid in await get_all_hashes():
            raise HTTPException(status_code=409, detail="Ce livre a déjà été demandé")
        ok = await add_torrent(link, req.title)
        if ok:
            tracking.remember(req.guid)
        return {"success": ok}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erreur ajout torrent qBittorrent")
        raise HTTPException(status_code=502, detail="qBittorrent indisponible")


@app.get("/api/popular")
async def api_popular():
    if not popular.enabled():
        raise HTTPException(status_code=404, detail="Classement non configuré")
    return await popular.get_lists(await _requested_hashes())


@app.get("/api/covers/{itunes_id}.jpg")
async def api_cover(itunes_id: int):
    path = popular.cover_path(itunes_id)
    if not path.is_file():
        artwork = search.get_artwork(itunes_id)
        if not artwork:
            raise HTTPException(status_code=404, detail="Couverture introuvable")
        try:
            content = await metadata.download_cover(artwork)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        except Exception as exc:
            logger.warning("couverture %s indisponible : %s", itunes_id, type(exc).__name__)
            raise HTTPException(status_code=502, detail="Couverture indisponible")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=2592000"})


@app.post("/api/popular/{info_hash}/download")
async def api_popular_download(info_hash: str):
    # Seuls les livres du classement sont acceptés : le client ne choisit pas une cible libre.
    if not popular.has_release(info_hash):
        raise HTTPException(status_code=404, detail="Livre absent du classement, rechargez la page")
    try:
        if info_hash in await get_all_hashes():
            raise HTTPException(status_code=409, detail="Ce livre a déjà été demandé")
        ok = await add_torrent_file(await c411.get_torrent_file(info_hash))
        if ok:
            tracking.remember(info_hash)
        return {"success": ok}
    except HTTPException:
        raise
    except Exception as exc:
        # Pas de trace complète : l'URL C411 contient la clé API.
        logger.error("Erreur ajout d'un livre populaire : %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="C411 ou qBittorrent indisponible")


@app.get("/api/status")
async def api_status():
    try:
        return {"torrents": await tracking.follow(await get_torrents())}
    except Exception:
        logger.exception("Erreur récupération torrents")
        raise HTTPException(status_code=502, detail="qBittorrent indisponible")


@app.get("/api/health")
async def api_health():
    """Liveness : renvoie toujours 200 si le process tourne."""
    return {"status": "ok"}


@app.get("/api/health/deps")
async def api_health_deps():
    """Readiness : état réel des dépendances (Prowlarr/qBittorrent) pour le monitoring."""
    prowlarr_ok, qbit_ok = await ping_prowlarr(), await ping_qbit()
    ok = prowlarr_ok and qbit_ok
    return JSONResponse(
        status_code=200 if ok else 503,
        content={"status": "ok" if ok else "degraded", "prowlarr": prowlarr_ok, "qbit": qbit_ok},
    )


@app.get("/api/config")
async def api_config():
    return {"library_url": settings.library_url, "popular": popular.enabled()}


app.mount("/", StaticFiles(directory="frontend", html=True), name="static")
