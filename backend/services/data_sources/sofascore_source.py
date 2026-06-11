"""
Fuente Sofascore — partidos recientes + H2H vía API JSON pública.

Endpoints usados:
  - Búsqueda:        /api/v1/search/all?q={name}
  - Últimos eventos: /api/v1/team/{id}/events/last/{page}

Salida: estructura estilo football-data v4 ({"matches": [...]}) para que los
motores existentes (form_engine, poisson, stats_service) la consuman sin cambios.

Resolución de IDs: se prioriza un override hardcodeado para las selecciones que
conocemos con certeza y, para el resto, se resuelve por búsqueda y se cachea
30 días. Hardcodear los 48 IDs a ciegas arriesga datos incorrectos; la búsqueda
cacheada es más robusta.
"""

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from services.data_sources.base_source import BaseSource

logger = logging.getLogger(__name__)

# IDs de Sofascore verificados para selecciones principales del Mundial 2026.
# El resto se resuelve dinámicamente por búsqueda (y se cachea).
_TEAM_ID_OVERRIDES: dict[str, int] = {
    "argentina": 4810,
    "brazil": 4716,
    "france": 4481,
    "spain": 4698,
    "england": 4713,
    "portugal": 4704,
    "netherlands": 4711,
    "germany": 4714,
    "belgium": 4717,
    "italy": 4707,
    "croatia": 4708,
    "uruguay": 4712,
    "mexico": 4718,
    "united states": 4753,
    "usa": 4753,
    "colombia": 4699,
    "japan": 4721,
    "morocco": 4719,
    "senegal": 4760,
    "switzerland": 4715,
    "south korea": 4742,
    "canada": 4744,
}

# Mapa de nombre de torneo Sofascore → (code football-data, es_amistoso)
_TOURNAMENT_HINTS = [
    ("world cup qualification", "WCQ", False),
    ("world cup",               "WC",  False),
    ("european championship qualification", "ELC", False),
    ("european championship",   "EC",  False),
    ("uefa euro",               "EC",  False),
    ("nations league",          "NL",  False),
    ("copa america",            "CA",  False),
    ("copa américa",            "CA",  False),
    ("africa cup",              "AFR", False),
    ("asian cup",               "ASI", False),
    ("gold cup",                "GLD", False),
    ("friendly",                "FRIENDLY", True),
    ("amistoso",                "FRIENDLY", True),
]


class SofascoreSource(BaseSource):
    name = "sofascore"
    domain = "api.sofascore.com"
    BASE = "https://api.sofascore.com/api/v1"

    # ── Resolución de ID de equipo ───────────────────────────────────────
    async def resolve_team_id(self, db: Session, team_name: str) -> int | None:
        key = team_name.lower().strip()
        if key in _TEAM_ID_OVERRIDES:
            return _TEAM_ID_OVERRIDES[key]

        cache_key = f"src:sofascore:teamid:{key}"
        cached = self.cache_get(db, cache_key)
        if cached:
            return cached.get("id")

        data = await self.get_json(f"{self.BASE}/search/all", params={"q": team_name})
        if not data:
            return None

        # Buscar el primer resultado de tipo 'team' que sea selección nacional
        team_id = None
        for res in data.get("results", []):
            if res.get("type") != "team":
                continue
            entity = res.get("entity") or {}
            if entity.get("national") or entity.get("type") == 1:
                team_id = entity.get("id")
                break
        # Si no hay 'national', usar el primer team
        if team_id is None:
            for res in data.get("results", []):
                if res.get("type") == "team":
                    team_id = (res.get("entity") or {}).get("id")
                    break

        if team_id:
            self.cache_set(db, cache_key, {"id": team_id}, hours=24 * 30)
            logger.info("[sofascore] Resuelto %s → team_id=%s", team_name, team_id)
        return team_id

    # ── Conversión de evento Sofascore → formato football-data ───────────
    @staticmethod
    def _competition_for(tournament_name: str) -> dict:
        low = (tournament_name or "").lower()
        for hint, code, is_friendly in _TOURNAMENT_HINTS:
            if hint in low:
                return {
                    "name": tournament_name,
                    "code": code if not is_friendly else "",
                    "type": "FRIENDLY" if is_friendly else "LEAGUE",
                }
        return {"name": tournament_name or "Internacional", "code": "", "type": "LEAGUE"}

    @classmethod
    def _convert_event(cls, ev: dict) -> dict | None:
        status_type = (ev.get("status") or {}).get("type")
        if status_type != "finished":
            return None

        home = ev.get("homeTeam") or {}
        away = ev.get("awayTeam") or {}
        hs = ev.get("homeScore") or {}
        as_ = ev.get("awayScore") or {}

        ts = ev.get("startTimestamp")
        utc_date = (
            datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            if ts else ""
        )

        tournament = (ev.get("tournament") or {}).get("name", "")

        return {
            "utcDate": utc_date,
            "status": "FINISHED",
            "competition": cls._competition_for(tournament),
            "homeTeam": {"id": home.get("id"), "name": home.get("name"), "shortName": home.get("nameCode")},
            "awayTeam": {"id": away.get("id"), "name": away.get("name"), "shortName": away.get("nameCode")},
            "score": {
                "fullTime": {"home": hs.get("current"), "away": as_.get("current")},
                "halfTime": {"home": hs.get("period1"), "away": as_.get("period1")},
            },
        }

    # ── Partidos recientes ───────────────────────────────────────────────
    async def fetch_recent_matches(self, db: Session, team_id: int, pages: int = 2) -> dict:
        """
        Devuelve {"matches": [...]} en formato football-data v4 con los
        partidos FINALIZADOS más recientes del equipo.
        """
        cache_key = f"src:sofascore:team:{team_id}:events"
        cached = self.cache_get(db, cache_key)
        if cached:
            n = len(cached.get("matches", []))
            logger.info("[sofascore] Cache HIT team %s → %d partidos", team_id, n)
            return cached

        all_events = []
        for page in range(pages):
            data = await self.get_json(f"{self.BASE}/team/{team_id}/events/last/{page}")
            if not data:
                break
            all_events.extend(data.get("events", []))
            if not data.get("hasNextPage"):
                break

        matches = [m for m in (self._convert_event(e) for e in all_events) if m]
        # Ordenar por fecha descendente
        matches.sort(key=lambda m: m.get("utcDate", ""), reverse=True)
        result = {"matches": matches}

        logger.info("[sofascore] team %s → %d partidos finalizados convertidos", team_id, len(matches))
        if matches:
            self.cache_set(db, cache_key, result, hours=6)
        return result

    # ── H2H entre dos equipos ────────────────────────────────────────────
    async def fetch_h2h(self, db: Session, home_id: int, away_id: int, home_matches: dict) -> dict:
        """
        Construye el H2H filtrando los partidos recientes del equipo local
        donde el rival fue el visitante. Formato football-data (compute_h2h).
        """
        cache_key = f"src:sofascore:h2h:{home_id}:{away_id}"
        cached = self.cache_get(db, cache_key)
        if cached:
            return cached

        h2h_matches = []
        for m in home_matches.get("matches", []):
            hid = (m.get("homeTeam") or {}).get("id")
            aid = (m.get("awayTeam") or {}).get("id")
            if {hid, aid} == {home_id, away_id}:
                h2h_matches.append(m)

        result = {
            "matches": h2h_matches,
            "aggregates": {
                "homeTeam": {"id": home_id},
                "awayTeam": {"id": away_id},
            },
        }
        self.cache_set(db, cache_key, result, hours=24 * 7)
        logger.info("[sofascore] H2H %s vs %s → %d encuentros", home_id, away_id, len(h2h_matches))
        return result
