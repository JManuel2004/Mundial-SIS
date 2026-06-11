"""
Motor de contexto — analiza factores situacionales y tácticos del partido.

Factores analizados:
    1. Necesidad de resultado: clasifica cada equipo según su posición en la tabla
       y los partidos restantes (debe ganar / le vale empate / ya clasificado / etc.)
    2. Factor H2H psicológico: si un equipo domina el historial (+3 victorias seguidas),
       se aplica un bonus de confianza del 5% a sus probabilidades
    3. Ajuste por presión: partidos donde ambos equipos necesitan ganar generan
       más goles y menos empates (alta presión → alta varianza)
    4. Ajuste por forma diferencial: si hay >20 puntos de diferencia en el form index,
       se aplica una corrección menor a las probabilidades
    5. Fase del torneo: en eliminatorias el empate lleva a prórroga/penales
"""

import logging

logger = logging.getLogger(__name__)

# Etiquetas legibles para el usuario
_NEED_LABELS = {
    "clasificado":        "Ya clasificado",
    "puede_perder":       "Puede permitirse el empate",
    "sirve_empate":       "Le vale el empate",
    "debe_ganar":         "Debe ganar",
    "eliminado_probable": "Prácticamente eliminado",
    "eliminado":          "Eliminado",
    "ultimo_grupo":       "Última jornada de grupo",
    "neutro":             "Sin presión definida",
}


def _classify_need(standing: dict | None) -> str:
    """Clasifica la necesidad de resultado de un equipo basándose en su tabla."""
    if not standing:
        return "neutro"

    pos = standing.get("position", 4)
    pts = standing.get("points", 0)
    played = standing.get("playedGames", 0)
    remaining = max(3 - played, 0)
    max_pts = pts + remaining * 3

    # Fase de grupos ya concluida
    if played >= 3:
        return "clasificado" if pos <= 2 else "eliminado"

    # Eliminación matemática casi segura
    if max_pts < 4 and remaining <= 1:
        return "eliminado_probable"

    # Necesidad crítica
    if pts == 0 and played == 2:
        return "debe_ganar"

    # Muy bien posicionado
    if pos <= 2 and pts >= 6:
        return "puede_perder"

    if pos <= 2 and pts >= 4:
        return "sirve_empate"

    # Bajo con tiempo
    if pts <= 1 and played >= 1:
        return "debe_ganar"

    if pts >= 3 and remaining >= 1:
        return "sirve_empate"

    if remaining == 1:
        return "ultimo_grupo"

    return "neutro"


def _h2h_factor(h2h: dict, home_team: str, away_team: str) -> tuple[float, float, str]:
    """
    Calcula el bonus psicológico del H2H.

    Si un equipo tiene ≥60% de victorias con ≥3 partidos H2H, se aplica
    un bonus de +0.05 a sus probabilidades (factor psicológico demostrado
    en estudios de rendimiento bajo presión competitiva).

    Retorna: (bonus_local, bonus_visitante, descripción)
    """
    total = h2h.get("total_matches", 0)
    if total < 3:
        return 0.0, 0.0, ""

    hw = h2h.get("home_wins", 0)
    aw = h2h.get("away_wins", 0)
    draws = h2h.get("draws", 0)

    home_ratio = hw / total
    away_ratio = aw / total

    if home_ratio >= 0.60 and hw >= 3:
        return 0.05, 0.0, f"{home_team} domina el H2H ({hw}V-{draws}E-{aw}D en {total} encuentros)"

    if away_ratio >= 0.60 and aw >= 3:
        return 0.0, 0.05, f"{away_team} domina el H2H ({aw}V-{draws}E-{hw}D en {total} encuentros)"

    return 0.0, 0.0, f"H2H equilibrado: {hw}V-{draws}E-{aw}D en {total} encuentros"


def _apply_pressure(probs: dict, home_need: str, away_need: str) -> dict:
    """
    Ajusta probabilidades según la presión situacional del partido.

    Ambos equipos bajo presión máxima → más goles, menos empates.
    Local ya clasificado → ligera caída de probabilidad local.
    """
    p = dict(probs)

    both_pressure = home_need == "debe_ganar" and away_need == "debe_ganar"

    if both_pressure:
        # Alta presión → menor probabilidad de empate, más goles
        reduction = 0.04
        p["draw"]     = max(0.10, p["draw"] - reduction)
        p["home_win"] = p["home_win"] + reduction * 0.5
        p["away_win"] = p["away_win"] + reduction * 0.5
        p["over_25"]  = min(0.92, p["over_25"] + 0.05)
        p["under_25"] = max(0.08, 1.0 - p["over_25"])

    elif home_need in ("clasificado", "puede_perder"):
        # Local puede rotar o bajar intensidad
        p["home_win"] = max(0.08, p["home_win"] - 0.03)
        p["away_win"] = p["away_win"] + 0.02
        p["draw"]     = p["draw"] + 0.01

    # Renormalizar 1X2
    total = p["home_win"] + p["draw"] + p["away_win"]
    if total > 0:
        p["home_win"] = round(p["home_win"] / total, 4)
        p["draw"]     = round(p["draw"] / total, 4)
        p["away_win"] = round(p["away_win"] / total, 4)

    return p


def compute_context(
    home_team: str,
    away_team: str,
    h2h: dict,
    home_standing: dict | None,
    away_standing: dict | None,
    stage: str,
    probabilities: dict,
    home_form: dict,
    away_form: dict,
) -> dict:
    """
    Punto de entrada del motor de contexto.

    Recibe las probabilidades crudas del modelo Poisson y las ajusta
    según factores situacionales. Retorna probabilidades ajustadas
    y metadatos de contexto.
    """
    home_need = _classify_need(home_standing)
    away_need = _classify_need(away_standing)

    h2h_bonus_home, h2h_bonus_away, h2h_desc = _h2h_factor(h2h, home_team, away_team)

    adj = dict(probabilities)

    # Bonus H2H psicológico
    if h2h_bonus_home > 0:
        adj["home_win"] = min(0.90, adj["home_win"] + h2h_bonus_home)
        adj["away_win"] = max(0.05, adj["away_win"] - h2h_bonus_home)
    elif h2h_bonus_away > 0:
        adj["away_win"] = min(0.90, adj["away_win"] + h2h_bonus_away)
        adj["home_win"] = max(0.05, adj["home_win"] - h2h_bonus_away)

    # Ajuste por presión situacional
    adj = _apply_pressure(adj, home_need, away_need)

    # Ajuste por forma diferencial (suave, solo si diferencia > 20 puntos)
    home_fi = home_form.get("form_index", 50.0)
    away_fi  = away_form.get("form_index", 50.0)
    form_diff = home_fi - away_fi

    if abs(form_diff) > 20:
        delta = 0.03 * (1 if form_diff > 0 else -1)
        adj["home_win"] = max(0.05, min(0.90, adj["home_win"] + delta))
        adj["away_win"] = max(0.05, min(0.90, adj["away_win"] - delta))
        tot = adj["home_win"] + adj["draw"] + adj["away_win"]
        adj["home_win"] = round(adj["home_win"] / tot, 4)
        adj["draw"]     = round(adj["draw"] / tot, 4)
        adj["away_win"] = round(adj["away_win"] / tot, 4)

    is_knockout = stage not in ("GROUP_STAGE", "", None)

    logger.debug(
        "[Context] home_need=%s away_need=%s form_diff=%.1f knockout=%s",
        home_need, away_need, form_diff, is_knockout,
    )

    return {
        "home_need":              home_need,
        "away_need":              away_need,
        "home_need_label":        _NEED_LABELS.get(home_need, ""),
        "away_need_label":        _NEED_LABELS.get(away_need, ""),
        "h2h_description":        h2h_desc,
        "h2h_bonus_home":         h2h_bonus_home,
        "h2h_bonus_away":         h2h_bonus_away,
        "is_knockout":            is_knockout,
        "form_differential":      round(form_diff, 1),
        "adjusted_probabilities": adj,
    }
