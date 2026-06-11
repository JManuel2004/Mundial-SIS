from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import Match
from services.football_api import fetch_wc_matches
from datetime import datetime, timezone
import json

router = APIRouter(prefix="/api/matches", tags=["matches"])


def _sync_matches(db: Session, raw: dict):
    for m in raw.get("matches", []):
        match_id = str(m["id"])
        home = m.get("homeTeam", {})
        away = m.get("awayTeam", {})
        score = m.get("score", {}).get("fullTime", {})

        existing = db.query(Match).filter(Match.id == match_id).first()
        if not existing:
            existing = Match(id=match_id)
            db.add(existing)

        existing.home_team = home.get("name") or "TBD"
        existing.away_team = away.get("name") or "TBD"
        existing.home_team_code = home.get("tla")
        existing.away_team_code = away.get("tla")
        existing.home_team_id = home.get("id")
        existing.away_team_id = away.get("id")
        date_str = m.get("utcDate")
        if date_str:
            existing.match_date = datetime.fromisoformat(date_str.replace("Z", "+00:00")).replace(tzinfo=None)
        else:
            existing.match_date = None
        existing.group_name = m.get("group")
        existing.stage = m.get("stage")
        existing.status = m.get("status")
        existing.home_score = score.get("home")
        existing.away_score = score.get("away")

    db.commit()


@router.get("")
async def list_matches(db: Session = Depends(get_db)):
    try:
        raw = await fetch_wc_matches(db)
        _sync_matches(db, raw)
    except ValueError as e:
        raise HTTPException(status_code=503, detail={"error": True, "code": "FOOTBALL_API_ERROR", "message": str(e)})
    except Exception as e:
        raise HTTPException(status_code=503, detail={"error": True, "code": "FOOTBALL_API_ERROR", "message": "Error al obtener partidos de la API externa.", "detail": str(e)})

    matches = db.query(Match).order_by(Match.match_date).all()
    return [
        {
            "id": m.id,
            "home_team": m.home_team,
            "away_team": m.away_team,
            "home_team_code": m.home_team_code,
            "away_team_code": m.away_team_code,
            "match_date": m.match_date.isoformat() if m.match_date else None,
            "group_name": m.group_name,
            "stage": m.stage,
            "status": m.status,
            "home_score": m.home_score,
            "away_score": m.away_score,
        }
        for m in matches
    ]


@router.get("/{match_id}")
async def get_match(match_id: str, db: Session = Depends(get_db)):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(
            status_code=404,
            detail={"error": True, "code": "MATCH_NOT_FOUND", "message": "Partido no encontrado."},
        )
    return {
        "id": match.id,
        "home_team": match.home_team,
        "away_team": match.away_team,
        "home_team_code": match.home_team_code,
        "away_team_code": match.away_team_code,
        "match_date": match.match_date.isoformat() if match.match_date else None,
        "group_name": match.group_name,
        "stage": match.stage,
        "status": match.status,
        "home_score": match.home_score,
        "away_score": match.away_score,
    }
