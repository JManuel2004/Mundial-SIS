"""
Fuente FIFA — ranking oficial.

Intenta la API pública de FIFA y, si no responde (cambia con frecuencia),
recurre a un mapa estático curado del ranking (actualizado junio 2026).

El ranking FIFA cambia poco → se cachea 24h.
"""

import logging
from sqlalchemy.orm import Session

from services.data_sources.base_source import BaseSource

logger = logging.getLogger(__name__)

# Ranking FIFA curado (posición, puntos) — junio 2026. Fallback estable.
_STATIC_RANKING: dict[str, tuple[int, float]] = {
    "argentina": (1, 1886), "france": (2, 1859), "spain": (3, 1854),
    "england": (4, 1819), "brazil": (5, 1776), "portugal": (6, 1772),
    "netherlands": (7, 1759), "belgium": (8, 1740), "italy": (9, 1718),
    "germany": (10, 1716), "croatia": (11, 1707), "morocco": (12, 1694),
    "uruguay": (13, 1683), "colombia": (14, 1679), "japan": (15, 1652),
    "usa": (16, 1648), "united states": (16, 1648), "mexico": (17, 1646),
    "switzerland": (18, 1638), "senegal": (19, 1630), "denmark": (20, 1617),
    "iran": (21, 1611), "south korea": (22, 1575), "austria": (23, 1571),
    "australia": (24, 1554), "ukraine": (25, 1549), "ecuador": (26, 1548),
    "serbia": (27, 1538), "turkey": (28, 1530), "poland": (29, 1521),
    "egypt": (30, 1518), "nigeria": (31, 1512), "wales": (32, 1500),
    "canada": (33, 1498), "peru": (34, 1490), "tunisia": (35, 1488),
    "ivory coast": (36, 1485), "algeria": (37, 1483), "scotland": (38, 1480),
    "panama": (39, 1430), "paraguay": (40, 1425), "venezuela": (41, 1420),
    "costa rica": (42, 1418), "qatar": (43, 1415), "saudi arabia": (44, 1410),
    "cameroon": (45, 1408), "ghana": (46, 1400), "chile": (47, 1398),
    "south africa": (52, 1360), "dr congo": (55, 1345), "jordan": (62, 1290),
    "iraq": (65, 1270), "honduras": (78, 1200), "bolivia": (85, 1160),
    "new zealand": (96, 1100), "indonesia": (130, 980),
}

_DEFAULT_RANK = (90, 1150.0)


def static_rank(team_name: str) -> int:
    """Ranking FIFA estático de un equipo (coincidencia exacta o parcial)."""
    key = (team_name or "").lower().strip()
    if key in _STATIC_RANKING:
        return _STATIC_RANKING[key][0]
    for name, (rank, _pts) in _STATIC_RANKING.items():
        if name in key or key in name:
            return rank
    return _DEFAULT_RANK[0]


def static_points(team_name: str) -> float:
    """Puntos FIFA estáticos de un equipo (coincidencia exacta o parcial)."""
    key = (team_name or "").lower().strip()
    if key in _STATIC_RANKING:
        return float(_STATIC_RANKING[key][1])
    for name, (_rank, pts) in _STATIC_RANKING.items():
        if name in key or key in name:
            return float(pts)
    return _DEFAULT_RANK[1]


class FifaSource(BaseSource):
    name = "fifa"
    domain = "inside.fifa.com"
    min_delay = 0.5
    max_delay = 1.5
    # Endpoint público de FIFA (puede cambiar; se maneja con fallback).
    URL = "https://inside.fifa.com/api/ranking-overview"

    async def fetch_ranking(self, db: Session) -> dict:
        """
        Devuelve {name_lower: {"rank": int, "points": float, "live": bool}}.
        Intenta la API y cae al mapa estático si falla.
        """
        cache_key = "src:fifa:ranking"
        cached = self.cache_get(db, cache_key)
        if cached:
            return cached

        ranking = {}
        live = False
        data = await self.get_json(self.URL, params={"locale": "en", "rankingType": "FIFA"})

        if data and isinstance(data, dict):
            try:
                rows = data.get("rankings") or data.get("items") or []
                for row in rows:
                    team = row.get("name") or (row.get("team") or {}).get("name")
                    rank = row.get("rankingItem", {}).get("rank") or row.get("rank")
                    pts = row.get("rankingItem", {}).get("totalPoints") or row.get("points")
                    if team and rank:
                        ranking[team.lower().strip()] = {
                            "rank": int(rank),
                            "points": float(pts) if pts else 0.0,
                            "live": True,
                        }
                if ranking:
                    live = True
                    logger.info("[fifa] Ranking en vivo: %d equipos", len(ranking))
            except Exception as e:
                logger.warning("[fifa] Error parseando ranking en vivo: %s", e)

        if not ranking:
            logger.info("[fifa] Usando ranking estático curado (API no disponible)")
            ranking = {
                name: {"rank": r, "points": float(p), "live": False}
                for name, (r, p) in _STATIC_RANKING.items()
            }

        result = {"ranking": ranking, "live": live}
        self.cache_set(db, cache_key, result, hours=24)
        return result

    @staticmethod
    def lookup(ranking: dict, team_name: str) -> dict:
        """Busca un equipo en el ranking con coincidencia exacta o parcial."""
        table = ranking.get("ranking", {})
        key = team_name.lower().strip()
        if key in table:
            return table[key]
        for name, entry in table.items():
            if name in key or key in name:
                return entry
        return {"rank": _DEFAULT_RANK[0], "points": _DEFAULT_RANK[1], "live": False}
