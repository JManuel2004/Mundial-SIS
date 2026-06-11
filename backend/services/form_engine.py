"""
Motor de forma ponderada — evalúa el estado actual de un equipo.

No todos los partidos valen igual. Este motor aplica:

1. Decaimiento exponencial temporal: el partido más reciente pesa ~33% más
   que el de hace 5 partidos.
   Peso temporal: decay^i donde decay=0.75 e i=0 para el partido más reciente.

2. Ponderación por importancia de la competición:
   Mundial / Eurocopa / Copa América = 1.0
   Clasificatorias = 0.85
   Competiciones de clubes top = 0.88
   Amistosos = 0.50

3. Rendimiento ponderado del partido:
   Victoria=1.0, Empate=0.4, Derrota=0.0
   + bonus de diferencia de goles (tanh-acotado): recompensa victorias amplias

Índice de forma final: 0–100 que resume el estado del equipo.
"""

import numpy as np
import logging

from services.data_sources.fifa_source import static_rank

logger = logging.getLogger(__name__)

_TIME_DECAY = 0.75  # Cada partido pasado vale 25% menos que el anterior


def _opponent_quality(opp_rank: int) -> float:
    """
    Multiplicador de peso por calidad del rival (basado en ranking FIFA).

    Una victoria contra un top-20 pesa 3x más que contra un equipo por
    debajo del puesto 60. Así, golear a rivales débiles no infla la forma.
    """
    if opp_rank <= 20:
        return 3.0
    if opp_rank <= 40:
        return 2.0
    if opp_rank <= 60:
        return 1.3
    return 1.0

# Pesos por competición — basados en código de la API football-data.org
_COMP_WEIGHTS: dict[str, float] = {
    "WC":  1.00,  # FIFA World Cup
    "EC":  1.00,  # UEFA Euro
    "CA":  1.00,  # Copa América
    "CL":  0.90,  # UEFA Champions League
    "PL":  0.88,  # Premier League
    "BL1": 0.88,  # Bundesliga
    "PD":  0.88,  # La Liga
    "SA":  0.85,  # Serie A
    "FL1": 0.85,  # Ligue 1
    "ELC": 0.85,  # European Qualifiers
    "WCQ": 0.85,  # World Cup Qualifiers
    "NL":  0.82,  # UEFA Nations League
    "UNL": 0.82,
    "CLI": 0.88,  # Copa Libertadores
    "BSA": 0.80,  # Campeonato Brasileiro
    "DED": 0.82,  # Eredivisie
}
_DEFAULT_WEIGHT = 0.65
_FRIENDLY_WEIGHT = 0.50


def _comp_weight(match: dict) -> float:
    """Determina el peso de la competición de un partido."""
    comp = match.get("competition") or {}
    code = comp.get("code", "")
    name = (comp.get("name") or "").lower()
    ctype = (comp.get("type") or "").upper()

    if "friendly" in name or "amistoso" in name or ctype == "FRIENDLY":
        return _FRIENDLY_WEIGHT

    return _COMP_WEIGHTS.get(code, _DEFAULT_WEIGHT)


def _result_for_team(match: dict, team_id: int) -> tuple[str, int, int]:
    home_id = (match.get("homeTeam") or {}).get("id")
    ft = (match.get("score") or {}).get("fullTime") or {}
    hg = ft.get("home") or 0
    ag = ft.get("away") or 0
    scored, conceded = (hg, ag) if team_id == home_id else (ag, hg)
    if scored > conceded:
        return "W", scored, conceded
    if scored == conceded:
        return "D", scored, conceded
    return "L", scored, conceded


def compute_weighted_form(matches_data: dict, team_id: int) -> dict:
    """
    Calcula el índice de forma ponderado para un equipo.

    Retorna un dict con:
        form_index       — número 0-100
        matches_used     — cuántos partidos contribuyeron al cálculo
        avg_comp_weight  — calidad media de las competiciones
        weighted_breakdown — detalle por partido (para debugging)
    """
    finished = [m for m in (matches_data.get("matches") or []) if m.get("status") == "FINISHED"]
    finished.sort(key=lambda m: m.get("utcDate", ""), reverse=True)
    recent = finished[:10]

    if not recent:
        return {
            "form_index":        50.0,
            "matches_used":      0,
            "avg_comp_weight":   0.65,
            "weighted_breakdown": [],
        }

    total_weight = 0.0
    weighted_score = 0.0
    breakdown = []

    for i, match in enumerate(recent):
        result, scored, conceded = _result_for_team(match, team_id)

        # Peso temporal: partido más reciente tiene peso 1.0
        time_w = _TIME_DECAY ** i

        # Peso por competición
        comp_w = _comp_weight(match)

        # Calidad del rival (ranking FIFA)
        home_id = (match.get("homeTeam") or {}).get("id")
        opp = (match.get("awayTeam") if team_id == home_id else match.get("homeTeam")) or {}
        opp_rank = static_rank(opp.get("name", ""))
        opp_q = _opponent_quality(opp_rank)

        if result == "L":
            # Perder contra un rival fuerte es excusable: crédito parcial y peso
            # normal (no inflamos el denominador 3x por una derrota).
            match_score = round(min(0.45, (opp_q - 1.0) / 2.0 * 0.45), 3)
            weight = time_w * comp_w
        else:
            # Ganar/empatar contra rival fuerte vale mucho más.
            base = 1.0 if result == "W" else 0.4
            gd_bonus = float(np.tanh((scored - conceded) * 0.25)) * 0.15
            match_score = float(np.clip(base + gd_bonus, 0.0, 1.15))
            weight = time_w * comp_w * opp_q

        weighted_score += match_score * weight
        total_weight += weight

        breakdown.append({
            "result":      result,
            "goals":       f"{scored}-{conceded}",
            "opp_rank":    opp_rank,
            "opp_quality": round(opp_q, 2),
            "time_weight": round(time_w, 3),
            "comp_weight": round(comp_w, 2),
            "match_score": round(match_score, 3),
        })

    if total_weight == 0:
        form_index = 50.0
    else:
        # Escalar: raw ≈1.0 → ~95, raw ≈0.0 → ~5
        raw = weighted_score / total_weight
        form_index = float(np.clip(raw * 90.0 + 5.0, 0.0, 100.0))

    avg_cw = sum(b["comp_weight"] for b in breakdown) / len(breakdown)

    logger.debug("[Form] team_id=%s  form_index=%.1f  matches_used=%d", team_id, form_index, len(recent))

    return {
        "form_index":        round(form_index, 1),
        "matches_used":      len(recent),
        "avg_comp_weight":   round(avg_cw, 2),
        "weighted_breakdown": breakdown,
    }
