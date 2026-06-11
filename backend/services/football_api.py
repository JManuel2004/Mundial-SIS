"""
Capa de acceso a football-data.org v4.

Reglas de caché (SQLite):
  - Partidos WC 2026:        6 horas
  - Historial de un equipo:  6 horas
  - H2H de un partido:       6 horas
  - Standings:                1 hora

Plan gratuito: 10 req/min, 100 req/día → la caché es crítica para no quemarlo.
"""

import os
import json
import logging
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
import httpx
from models import ApiCache

logger = logging.getLogger(__name__)

BASE_URL = "https://api.football-data.org/v4"
CACHE_HOURS = 6


def _get_api_key() -> str:
    key = os.getenv("FOOTBALL_DATA_API_KEY")
    if not key:
        raise ValueError("FOOTBALL_DATA_API_KEY no configurada. Revisa tu .env")
    return key


def _get_cache(db: Session, key: str) -> dict | None:
    entry = db.query(ApiCache).filter(ApiCache.key == key).first()
    if entry and entry.expires_at > datetime.utcnow():
        return json.loads(entry.data)
    return None


def _set_cache(db: Session, key: str, data: dict, hours: int = CACHE_HOURS):
    expires_at = datetime.utcnow() + timedelta(hours=hours)
    entry = db.query(ApiCache).filter(ApiCache.key == key).first()
    if entry:
        entry.data = json.dumps(data)
        entry.expires_at = expires_at
    else:
        entry = ApiCache(key=key, data=json.dumps(data), expires_at=expires_at)
        db.add(entry)
    db.commit()


async def fetch_wc_matches(db: Session) -> dict:
    cache_key = "wc_matches_2026"
    cached = _get_cache(db, cache_key)
    if cached:
        return cached

    api_key = _get_api_key()
    url = f"{BASE_URL}/competitions/WC/matches"
    logger.info("[football_api] GET %s?season=2026", url)

    async with httpx.AsyncClient() as client:
        resp = await client.get(
            url,
            params={"season": "2026"},
            headers={"X-Auth-Token": api_key},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()

    total = len(data.get("matches", []))
    logger.info("[football_api] WC 2026: %d partidos recibidos", total)
    _set_cache(db, cache_key, data)
    return data


async def fetch_team_matches(db: Session, team_id: int, team_name: str = "", limit: int = 15) -> dict:
    """
    Obtiene los últimos N partidos FINALIZADOS de un equipo.

    Usa status=FINISHED para evitar que la API devuelva partidos futuros
    del WC 2026 en lugar de historial previo.
    """
    cache_key = f"team_matches_{team_id}"
    cached = _get_cache(db, cache_key)
    if cached:
        finished_count = sum(1 for m in cached.get("matches", []) if m.get("status") == "FINISHED")
        logger.info("[football_api] Cache HIT team %s (%s) → %d finished matches", team_id, team_name, finished_count)
        return cached

    api_key = _get_api_key()
    url = f"{BASE_URL}/teams/{team_id}/matches"
    logger.info("[football_api] Fetching team %s (%s) matches...", team_id, team_name or "?")

    async with httpx.AsyncClient() as client:
        resp = await client.get(
            url,
            params={"status": "FINISHED", "limit": limit},
            headers={"X-Auth-Token": api_key},
            timeout=30,
        )

        if resp.status_code == 403:
            # Plan gratuito no permite acceso a ciertos equipos/competiciones
            logger.warning(
                "[football_api] 403 team %s (%s) — plan gratuito puede no tener acceso. "
                "Usando datos vacíos.",
                team_id, team_name,
            )
            empty = {"matches": [], "team": {"id": team_id, "name": team_name}}
            _set_cache(db, cache_key, empty, hours=1)
            return empty

        if resp.status_code == 429:
            logger.warning("[football_api] Rate limit (429) para team %s — devolviendo caché vacía temporal", team_id)
            empty = {"matches": [], "team": {"id": team_id, "name": team_name}}
            return empty  # No cachear el rate limit

        resp.raise_for_status()
        data = resp.json()

    finished = [m for m in data.get("matches", []) if m.get("status") == "FINISHED"]
    total = len(data.get("matches", []))
    logger.info(
        "[football_api] Found %d finished matches (of %d total) for team %s (%s)",
        len(finished), total, team_id, team_name or "?",
    )

    # Verificar que al menos haya algunos datos útiles
    if len(finished) == 0 and total > 0:
        logger.warning(
            "[football_api] Team %s: %d matches but 0 FINISHED — la API puede estar devolviendo "
            "solo partidos futuros. Muestra: %s",
            team_id,
            total,
            [m.get("status") for m in data.get("matches", [])[:3]],
        )

    logger.info("[football_api] Cache saved for team %s (%s)", team_id, team_name or "?")
    _set_cache(db, cache_key, data)
    return data


async def fetch_h2h(db: Session, match_id: str) -> dict:
    cache_key = f"h2h_{match_id}"
    cached = _get_cache(db, cache_key)
    if cached:
        return cached

    api_key = _get_api_key()
    logger.info("[football_api] Fetching H2H for match %s", match_id)

    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{BASE_URL}/matches/{match_id}/head2head",
            headers={"X-Auth-Token": api_key},
            timeout=30,
        )

        if resp.status_code in (403, 404):
            logger.warning("[football_api] H2H match %s → %d, devolviendo vacío", match_id, resp.status_code)
            empty = {"head2head": {"numberOfMatches": 0}, "matches": []}
            _set_cache(db, cache_key, empty)
            return empty

        resp.raise_for_status()
        data = resp.json()

    h2h_count = data.get("head2head", {}).get("numberOfMatches", len(data.get("matches", [])))
    logger.info("[football_api] H2H match %s → %d encuentros previos", match_id, h2h_count)
    _set_cache(db, cache_key, data)
    return data


async def fetch_wc_standings(db: Session) -> dict:
    cache_key = "wc_standings_2026"
    cached = _get_cache(db, cache_key)
    if cached:
        return cached

    api_key = _get_api_key()
    logger.info("[football_api] Fetching WC 2026 standings")

    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{BASE_URL}/competitions/WC/standings",
            params={"season": "2026"},
            headers={"X-Auth-Token": api_key},
            timeout=30,
        )

        if resp.status_code == 404:
            # El torneo aún no tiene standings disponibles
            logger.warning("[football_api] Standings WC 2026 no disponibles aún (404)")
            empty = {"standings": []}
            _set_cache(db, cache_key, empty, hours=1)
            return empty

        resp.raise_for_status()
        data = resp.json()

    logger.info("[football_api] Standings WC 2026 recibidos")
    _set_cache(db, cache_key, data, hours=1)
    return data


async def preload_team_histories(db: Session):
    """
    Precarga el historial de todos los equipos del Mundial al arrancar.

    Se ejecuta en background tras el startup para que el primer análisis
    del usuario ya tenga datos en caché.
    Respeta el rate limit del plan gratuito (10 req/min) con pausas de 7s.
    """
    import asyncio

    logger.info("[football_api] Iniciando precarga de historiales de equipos WC 2026...")

    try:
        wc_data = await fetch_wc_matches(db)
    except Exception as e:
        logger.error("[football_api] Precarga cancelada — no se pudo obtener partidos WC: %s", e)
        return

    # Recopilar equipos únicos con su ID y nombre
    teams: dict[int, str] = {}
    for m in wc_data.get("matches", []):
        ht = m.get("homeTeam") or {}
        at = m.get("awayTeam") or {}
        if ht.get("id") and ht.get("name"):
            teams[ht["id"]] = ht["name"]
        if at.get("id") and at.get("name"):
            teams[at["id"]] = at["name"]

    logger.info("[football_api] %d equipos detectados en WC 2026", len(teams))

    loaded = 0
    skipped = 0
    for team_id, team_name in teams.items():
        # Saltar si ya está en caché
        if _get_cache(db, f"team_matches_{team_id}"):
            logger.info("[football_api] Cache HIT team %s (%s) — skipping", team_id, team_name)
            skipped += 1
            continue

        try:
            await fetch_team_matches(db, team_id, team_name=team_name)
            loaded += 1
            # Pausa para no superar 10 req/min del plan gratuito
            await asyncio.sleep(7)
        except Exception as e:
            logger.warning("[football_api] No se pudo precargar team %s (%s): %s", team_id, team_name, e)
            await asyncio.sleep(3)

    logger.info(
        "[football_api] Precarga completada: %d cargados, %d desde caché, %d equipos total",
        loaded, skipped, len(teams),
    )
