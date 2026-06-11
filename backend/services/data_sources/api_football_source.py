"""
Fuente API-Football (api-sports.io) — historial real de selecciones + H2H.

Es una API oficial con clave: trae partidos finalizados, marcadores por tiempo,
competición y enfrentamientos directos. Vía limpia y autorizada (no scraping).

Endpoints (v3):
  - /teams?search={name}                       → resolver ID de selección
  - /fixtures?team={id}&last={n}               → últimos partidos
  - /fixtures/headtohead?h2h={id1}-{id2}&last  → H2H

Plan gratuito: ~100 req/día, 10/min → caché agresiva imprescindible.
Salida en formato football-data v4 para encajar con los motores existentes.
"""

import os
import logging
from sqlalchemy.orm import Session

from services.data_sources.base_source import BaseSource

logger = logging.getLogger(__name__)

# Estados de api-sports que cuentan como partido terminado
_FINISHED_STATUSES = {"FT", "AET", "PEN"}

# Mapa de nombre de competición → (code football-data, es_amistoso) para form_engine
_LEAGUE_HINTS = [
    ("world cup qualification", "WCQ", False),
    ("world cup",               "WC",  False),
    ("euro qualification",      "ELC", False),
    ("euro",                    "EC",  False),
    ("nations league",          "NL",  False),
    ("copa america",            "CA",  False),
    ("copa américa",            "CA",  False),
    ("africa cup",              "AFR", False),
    ("asian cup",               "ASI", False),
    ("gold cup",                "GLD", False),
    ("friendly",                "FRIENDLY", True),
    ("friendlies",              "FRIENDLY", True),
]


class ApiFootballSource(BaseSource):
    name = "api-football"
    domain = "v3.football.api-sports.io"
    BASE = "https://v3.football.api-sports.io"
    min_delay = 1.0
    max_delay = 2.0

    def __init__(self):
        super().__init__()
        self.api_key = os.getenv("API_FOOTBALL_KEY", "")

    def _headers(self) -> dict:
        return {"x-apisports-key": self.api_key}

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    # ── Resolución de ID ─────────────────────────────────────────────────
    async def resolve_team_id(self, db: Session, team_name: str) -> int | None:
        if not self.available:
            return None
        key = team_name.lower().strip()
        cache_key = f"src:apifootball:teamid:{key}"
        cached = self.cache_get(db, cache_key)
        if cached:
            return cached.get("id")

        data = await self.get_json(
            f"{self.BASE}/teams", params={"search": team_name}, extra_headers=self._headers()
        )
        if not data:
            return None

        resp = data.get("response", []) or []
        team_id = None
        # Preferir selección nacional
        for item in resp:
            team = item.get("team") or {}
            if team.get("national"):
                team_id = team.get("id")
                break
        if team_id is None and resp:
            team_id = (resp[0].get("team") or {}).get("id")

        if team_id:
            self.cache_set(db, cache_key, {"id": team_id}, hours=24 * 30)
            logger.info("[api-football] Resuelto %s → team_id=%s", team_name, team_id)
        else:
            logger.warning("[api-football] No se encontró ID para %s", team_name)
        return team_id

    # ── Conversión fixture → football-data v4 ────────────────────────────
    @staticmethod
    def _competition_for(league_name: str) -> dict:
        low = (league_name or "").lower()
        for hint, code, is_friendly in _LEAGUE_HINTS:
            if hint in low:
                return {
                    "name": league_name,
                    "code": "" if is_friendly else code,
                    "type": "FRIENDLY" if is_friendly else "LEAGUE",
                }
        return {"name": league_name or "Internacional", "code": "", "type": "LEAGUE"}

    @classmethod
    def _convert_fixture(cls, fx: dict) -> dict | None:
        fixture = fx.get("fixture") or {}
        status = (fixture.get("status") or {}).get("short")
        if status not in _FINISHED_STATUSES:
            return None

        league = fx.get("league") or {}
        teams = fx.get("teams") or {}
        goals = fx.get("goals") or {}
        score = fx.get("score") or {}
        ht = score.get("halftime") or {}

        home = teams.get("home") or {}
        away = teams.get("away") or {}

        return {
            "utcDate": fixture.get("date", ""),
            "status": "FINISHED",
            "competition": cls._competition_for(league.get("name", "")),
            "homeTeam": {"id": home.get("id"), "name": home.get("name"), "shortName": home.get("name")},
            "awayTeam": {"id": away.get("id"), "name": away.get("name"), "shortName": away.get("name")},
            "score": {
                "fullTime": {"home": goals.get("home"), "away": goals.get("away")},
                "halfTime": {"home": ht.get("home"), "away": ht.get("away")},
            },
        }

    # Temporadas a consultar (el plan gratuito no permite el parámetro `last`;
    # sí permite `season`). Se prueban de más reciente a más antigua.
    _SEASONS = [2024, 2023, 2022]

    # ── Partidos recientes ───────────────────────────────────────────────
    async def fetch_recent_matches(self, db: Session, team_id: int, limit: int = 15) -> dict:
        if not self.available:
            return {"matches": []}
        cache_key = f"src:apifootball:team:{team_id}:recent"
        cached = self.cache_get(db, cache_key)
        if cached:
            logger.info("[api-football] Cache HIT team %s → %d partidos", team_id, len(cached.get("matches", [])))
            return cached

        all_matches: list[dict] = []
        # Acumular temporadas hasta reunir suficientes partidos finalizados
        for season in self._SEASONS:
            data = await self.get_json(
                f"{self.BASE}/fixtures",
                params={"team": team_id, "season": season},
                extra_headers=self._headers(),
            )
            if not data:
                continue
            fixtures = data.get("response", []) or []
            converted = [m for m in (self._convert_fixture(f) for f in fixtures) if m]
            all_matches.extend(converted)
            if len(all_matches) >= limit:
                break

        all_matches.sort(key=lambda m: m.get("utcDate", ""), reverse=True)
        matches = all_matches[:limit]
        result = {"matches": matches}

        logger.info("[api-football] team %s → %d partidos finalizados", team_id, len(matches))
        if matches:
            self.cache_set(db, cache_key, result, hours=6)
        return result

    # ── H2H ──────────────────────────────────────────────────────────────
    async def fetch_h2h(self, db: Session, home_id: int, away_id: int, limit: int = 10) -> dict:
        if not self.available:
            return {"matches": [], "aggregates": {}}
        cache_key = f"src:apifootball:h2h:{home_id}:{away_id}"
        cached = self.cache_get(db, cache_key)
        if cached:
            return cached

        # El plan gratuito no permite `last`; sin él devuelve el historial completo.
        data = await self.get_json(
            f"{self.BASE}/fixtures/headtohead",
            params={"h2h": f"{home_id}-{away_id}"},
            extra_headers=self._headers(),
        )
        matches = []
        if data:
            fixtures = data.get("response", []) or []
            matches = [m for m in (self._convert_fixture(f) for f in fixtures) if m]
            matches.sort(key=lambda m: m.get("utcDate", ""))
            matches = matches[-limit:]  # más recientes

        result = {
            "matches": matches,
            "aggregates": {"homeTeam": {"id": home_id}, "awayTeam": {"id": away_id}},
        }
        self.cache_set(db, cache_key, result, hours=24 * 7)
        logger.info("[api-football] H2H %s vs %s → %d encuentros", home_id, away_id, len(matches))
        return result
