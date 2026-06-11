"""
Router de análisis — orquesta el pipeline estadístico completo por partido.
"""

import asyncio
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import Match
from services.football_api import fetch_wc_matches, fetch_wc_standings
from services.analysis_engine import run_analysis
from services.stats_service import compute_team_stats, compute_h2h
from services.data_sources.orchestrator import gather_match_data

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


def _build_standings_map(standings_data: dict) -> dict:
    """Convierte la respuesta de standings en un dict {team_id: standing_entry}."""
    result = {}
    for group in standings_data.get("standings", []):
        group_name = group.get("group", "")
        for entry in group.get("table", []):
            team_id = entry.get("team", {}).get("id")
            if team_id:
                result[team_id] = {
                    "position":    entry.get("position"),
                    "points":      entry.get("points", 0),
                    "playedGames": entry.get("playedGames", 0),
                    "won":         entry.get("won", 0),
                    "draw":        entry.get("draw", 0),
                    "lost":        entry.get("lost", 0),
                    "group":       group_name,
                }
    return result


@router.get("/{match_id}")
async def get_analysis(match_id: str, db: Session = Depends(get_db)):
    # Asegurar que el partido existe en la DB
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        try:
            raw = await fetch_wc_matches(db)
            from routers.matches import _sync_matches
            _sync_matches(db, raw)
        except Exception:
            pass
        match = db.query(Match).filter(Match.id == match_id).first()

    if not match:
        raise HTTPException(
            status_code=404,
            detail={"error": True, "code": "MATCH_NOT_FOUND", "message": "Partido no encontrado."},
        )

    # Obtener todos los partidos WC para localizar IDs de equipo
    try:
        raw_all = await fetch_wc_matches(db)
    except ValueError as e:
        raise HTTPException(
            status_code=503,
            detail={"error": True, "code": "FOOTBALL_API_ERROR", "message": str(e)},
        )

    # Preferir IDs guardados en BD; si no, buscar en la respuesta de la API
    home_team_id = match.home_team_id
    away_team_id = match.away_team_id

    if not home_team_id or not away_team_id:
        for m in raw_all.get("matches", []):
            if str(m["id"]) == match_id:
                home_team_id = (m.get("homeTeam") or {}).get("id")
                away_team_id = (m.get("awayTeam") or {}).get("id")
                # Persist for next time
                if home_team_id:
                    match.home_team_id = home_team_id
                if away_team_id:
                    match.away_team_id = away_team_id
                db.commit()
                break

    if not home_team_id or not away_team_id:
        raise HTTPException(
            status_code=422,
            detail={"error": True, "code": "INSUFFICIENT_DATA",
                    "message": "No hay suficientes datos para analizar este partido (equipos TBD)."},
        )

    # Standings (opcional — falla de forma silenciosa). Usa IDs football-data.
    standings_map = {}
    try:
        standings_data = await fetch_wc_standings(db)
        standings_map = _build_standings_map(standings_data)
    except Exception:
        pass
    home_standing = standings_map.get(home_team_id)
    away_standing = standings_map.get(away_team_id)

    # Datos en vivo vía orquestador (Sofascore + FIFA). Reemplaza el historial
    # de football-data.org, que el plan gratuito no expone.
    try:
        bundle = await gather_match_data(db, match.home_team, match.away_team)
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail={"error": True, "code": "DATA_SOURCE_ERROR",
                    "message": "Error al obtener datos de las fuentes en vivo.", "detail": str(e)},
        )

    home_src = bundle["home"]
    away_src = bundle["away"]
    h2h_data = bundle["h2h"]

    # IDs canónicos de los partidos scrapeados (Sofascore o sintéticos)
    src_home_id = home_src["team_id"]
    src_away_id = away_src["team_id"]
    home_matches = home_src["matches_data"]
    away_matches = away_src["matches_data"]

    # H2H resumido para los motores
    h2h_display = compute_h2h(match.home_team, match.away_team, h2h_data)
    h2h_summary = {
        "total_matches": h2h_display["total_matches"],
        "home_wins":     h2h_display["home_wins"],
        "away_wins":     h2h_display["away_wins"],
        "draws":         h2h_display["draws"],
    }

    # Ejecutar el motor de análisis
    engine_result = run_analysis(
        match_id          = match_id,
        home_team         = match.home_team,
        away_team         = match.away_team,
        home_team_id      = src_home_id,
        away_team_id      = src_away_id,
        home_team_code    = match.home_team_code,
        away_team_code    = match.away_team_code,
        stage             = match.stage or "",
        home_matches      = home_matches,
        away_matches      = away_matches,
        h2h               = h2h_summary,
        home_standing     = home_standing,
        away_standing     = away_standing,
        db                = db,
        home_data_quality = home_src["data_quality"],
        away_data_quality = away_src["data_quality"],
        home_sources      = home_src["data_sources"],
        away_sources      = away_src["data_sources"],
        home_fifa_rank    = home_src["fifa_rank"],
        away_fifa_rank    = away_src["fifa_rank"],
        home_fifa_points  = home_src["fifa_points"],
        away_fifa_points  = away_src["fifa_points"],
    )

    # Build display stats for StatsPanel (usa los partidos scrapeados)
    home_stats = compute_team_stats(match.home_team, src_home_id, home_matches, home_standing)
    away_stats = compute_team_stats(match.away_team, src_away_id, away_matches, away_standing)

    return {
        "match": {
            "id":             match.id,
            "home_team":      match.home_team,
            "away_team":      match.away_team,
            "home_team_code": match.home_team_code,
            "away_team_code": match.away_team_code,
            "date":           match.match_date.isoformat() if match.match_date else None,
            "group":          match.group_name,
            "stage":          match.stage,
            "home_score":     match.home_score,
            "away_score":     match.away_score,
            "status":         match.status,
        },
        **engine_result,
        "home_stats":   home_stats,
        "away_stats":   away_stats,
        "h2h":          h2h_display,
        "data_source":  "sofascore + fifa",
        "analyzed_at":  datetime.utcnow().isoformat(),
    }
