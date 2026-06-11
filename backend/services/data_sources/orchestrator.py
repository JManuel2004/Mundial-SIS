"""
Orquestador de fuentes de datos.

Coordina Sofascore (partidos recientes + H2H) y FIFA (ranking) con
fallback inteligente y caché. Corre ambos equipos en paralelo con
asyncio.gather y un presupuesto total de 30s.

Salida unificada por equipo:
{
    "team_name":     "Colombia",
    "team_id":       4699,            # ID Sofascore (o sintético)
    "matches_data":  {"matches": [...]},   # formato football-data v4
    "recent_count":  9,
    "fifa_rank":     14,
    "fifa_points":   1679,
    "data_sources":  ["sofascore", "fifa"],
    "data_quality":  0.85,
}
"""

import asyncio
import logging

from sqlalchemy.orm import Session

from services.data_sources.api_football_source import ApiFootballSource
from services.data_sources.sofascore_source import SofascoreSource
from services.data_sources.fifa_source import FifaSource

logger = logging.getLogger(__name__)

_TOTAL_BUDGET_SECONDS = 30.0

_apifootball = ApiFootballSource()
_sofascore = SofascoreSource()
_fifa = FifaSource()


def _synthetic_id(team_name: str) -> int:
    """ID estable derivado del nombre, para equipos sin ID Sofascore."""
    return abs(hash(team_name.lower().strip())) % 1_000_000 + 9_000_000


async def _gather_team(db: Session, team_name: str, fifa_ranking: dict) -> dict:
    """Recopila todos los datos disponibles de un equipo."""
    data_sources: list[str] = []
    team_id = None
    matches_data = {"matches": []}
    used_source = None

    # — Fuente primaria: API-Football (oficial, con clave) —
    if _apifootball.available:
        try:
            team_id = await _apifootball.resolve_team_id(db, team_name)
            if team_id:
                matches_data = await _apifootball.fetch_recent_matches(db, team_id)
                if matches_data.get("matches"):
                    used_source = "api-football"
        except Exception as e:
            logger.warning("[orchestrator] API-Football falló para %s: %s", team_name, e)

    # — Fuente secundaria: Sofascore (si la primaria no trajo nada) —
    if not matches_data.get("matches"):
        try:
            so_id = await _sofascore.resolve_team_id(db, team_name)
            if so_id:
                so_matches = await _sofascore.fetch_recent_matches(db, so_id)
                if so_matches.get("matches"):
                    team_id = so_id
                    matches_data = so_matches
                    used_source = "sofascore"
        except Exception as e:
            logger.warning("[orchestrator] Sofascore falló para %s: %s", team_name, e)

    recent_count = len(matches_data.get("matches", []))
    if used_source:
        data_sources.append(used_source)

    if not team_id:
        team_id = _synthetic_id(team_name)

    # — FIFA: ranking (compartido, ya obtenido) —
    fifa_entry = FifaSource.lookup(fifa_ranking, team_name)
    if fifa_ranking.get("live"):
        data_sources.append("fifa")

    # — Score de calidad de datos —
    if recent_count >= 5:
        quality = 0.60
    elif recent_count >= 3:
        quality = 0.45
    elif recent_count >= 1:
        quality = 0.30
    else:
        quality = 0.15  # solo ranking estático
    if fifa_ranking.get("live"):
        quality += 0.10
    quality = round(min(quality, 1.0), 2)

    return {
        "team_name":    team_name,
        "team_id":      team_id,
        "matches_data": matches_data,
        "recent_count": recent_count,
        "fifa_rank":    fifa_entry.get("rank"),
        "fifa_points":  fifa_entry.get("points"),
        "data_sources": data_sources,
        "data_quality": quality,
    }


async def gather_match_data(db: Session, home_team: str, away_team: str) -> dict:
    """
    Punto de entrada del orquestador.

    Devuelve datos unificados de ambos equipos + H2H. Best-effort:
    si se agota el presupuesto de 30s, devuelve lo que haya disponible.
    """
    logger.info("[orchestrator] Recopilando datos: %s vs %s", home_team, away_team)

    # Ranking FIFA primero (compartido por ambos equipos)
    try:
        fifa_ranking = await asyncio.wait_for(_fifa.fetch_ranking(db), timeout=12)
    except Exception as e:
        logger.warning("[orchestrator] FIFA ranking no disponible: %s", e)
        fifa_ranking = {"ranking": {}, "live": False}

    # Ambos equipos en paralelo
    try:
        home_data, away_data = await asyncio.wait_for(
            asyncio.gather(
                _gather_team(db, home_team, fifa_ranking),
                _gather_team(db, away_team, fifa_ranking),
            ),
            timeout=_TOTAL_BUDGET_SECONDS,
        )
    except asyncio.TimeoutError:
        logger.error("[orchestrator] Presupuesto de %ss agotado — datos parciales", _TOTAL_BUDGET_SECONDS)
        # Fallback mínimo con ranking
        home_data = await _minimal(db, home_team, fifa_ranking)
        away_data = await _minimal(db, away_team, fifa_ranking)

    # H2H — preferir API-Football (endpoint directo); si no, derivar de Sofascore
    h2h_data = {"matches": [], "aggregates": {}}
    home_via = home_data["data_sources"]
    try:
        if "api-football" in home_via and "api-football" in away_data["data_sources"]:
            h2h_data = await _apifootball.fetch_h2h(db, home_data["team_id"], away_data["team_id"])
        elif home_data["recent_count"] > 0:
            h2h_data = await _sofascore.fetch_h2h(
                db, home_data["team_id"], away_data["team_id"], home_data["matches_data"]
            )
    except Exception as e:
        logger.warning("[orchestrator] H2H falló: %s", e)

    logger.info(
        "[orchestrator] Listo: %s(q=%.2f, %s) vs %s(q=%.2f, %s) | H2H=%d",
        home_team, home_data["data_quality"], home_data["data_sources"],
        away_team, away_data["data_quality"], away_data["data_sources"],
        len(h2h_data.get("matches", [])),
    )

    return {"home": home_data, "away": away_data, "h2h": h2h_data}


async def _minimal(db: Session, team_name: str, fifa_ranking: dict) -> dict:
    fifa_entry = FifaSource.lookup(fifa_ranking, team_name)
    return {
        "team_name":    team_name,
        "team_id":      _synthetic_id(team_name),
        "matches_data": {"matches": []},
        "recent_count": 0,
        "fifa_rank":    fifa_entry.get("rank"),
        "fifa_points":  fifa_entry.get("points"),
        "data_sources": ["fifa"] if fifa_ranking.get("live") else [],
        "data_quality": 0.15,
    }
