"""
Motor de confianza del análisis — mide la calidad del dato disponible.

El modelo Dixon-Coles produce probabilidades calibradas, pero su fiabilidad
depende de la cantidad y calidad de los datos que lo alimentan.

Este motor produce un score de confianza entre 0.40 y 0.95 (nunca 100%;
ningún modelo es perfecto) basado en:

    • Cantidad de partidos recientes por equipo
    • Antigüedad de los partidos (¿son del último año?)
    • Disponibilidad de datos H2H
    • Calidad de las competiciones (¿amistosos o torneos reales?)
    • Incertidumbre del modelo (partidos muy equilibrados = más riesgo)

El score se muestra al usuario para que sepa cuánto peso dar al análisis.
"""

from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


def _count_finished(matches_data: dict) -> list:
    return [m for m in (matches_data.get("matches") or []) if m.get("status") == "FINISHED"]


def _count_recent(matches: list, months: int = 12) -> int:
    """Cuenta partidos jugados dentro de los últimos N meses."""
    cutoff = datetime.utcnow() - timedelta(days=months * 30)
    count = 0
    for m in matches[:5]:
        date_str = m.get("utcDate", "")
        if not date_str:
            count += 1  # Sin fecha → asumir reciente
            continue
        try:
            dt = datetime.fromisoformat(date_str.replace("Z", "+00:00")).replace(tzinfo=None)
            if dt >= cutoff:
                count += 1
        except Exception:
            count += 1
    return count


def compute_confidence(
    home_matches: dict,
    away_matches: dict,
    h2h: dict,
    home_form: dict,
    away_form: dict,
    poisson_result: dict,
    context: dict,
    scraped_quality: float | None = None,
) -> dict:
    """
    Calcula el score de confianza del análisis completo.

    Base: 0.75

    Deducciones:
        < 3 partidos en algún equipo:      -0.20
        3-5 partidos en algún equipo:      -0.10
        Sin datos H2H:                     -0.10
        < 3 partidos H2H:                  -0.05
        Competiciones mayoritariamente amistosas (avg < 0.65): -0.15
        Partidos mayormente > 12 meses:    -0.08
        Partido muy equilibrado (max_prob < 0.38): -0.05

    Bonificaciones:
        ≥ 10 partidos ambos equipos:       +0.05
        ≥ 5 partidos H2H:                 +0.05
        Alta calidad de competiciones (avg > 0.85): +0.03

    Rango final: [0.40, 0.95]
    """
    home_finished = _count_finished(home_matches)
    away_finished = _count_finished(away_matches)
    min_matches = min(len(home_finished), len(away_finished))

    home_recent5 = _count_recent(home_finished)
    away_recent5 = _count_recent(away_finished)

    h2h_total = h2h.get("total_matches", 0)
    home_avg_cw = home_form.get("avg_comp_weight", 0.65)
    away_avg_cw = away_form.get("avg_comp_weight", 0.65)
    avg_cw = (home_avg_cw + away_avg_cw) / 2

    score = 0.75
    warnings = []
    deductions = []

    # — Cantidad de partidos —
    if min_matches < 3:
        score -= 0.20
        warnings.append(f"Datos muy limitados: solo {min_matches} partidos disponibles por equipo")
        deductions.append("Pocos partidos (-0.20)")
    elif min_matches < 5:
        score -= 0.10
        warnings.append(f"Datos moderados: {min_matches} partidos por equipo")
        deductions.append("Partidos moderados (-0.10)")
    elif min_matches >= 10:
        score += 0.05
        deductions.append("Datos amplios (+0.05)")

    # — Datos H2H —
    if h2h_total == 0:
        score -= 0.10
        warnings.append("Sin historial de enfrentamientos directos disponible")
        deductions.append("Sin H2H (-0.10)")
    elif h2h_total < 3:
        score -= 0.05
        deductions.append("H2H escaso (-0.05)")
    elif h2h_total >= 5:
        score += 0.05
        deductions.append("H2H abundante (+0.05)")

    # — Calidad de competiciones —
    if avg_cw < 0.60:
        score -= 0.15
        warnings.append("Los partidos disponibles son mayoritariamente amistosos (baja competitividad)")
        deductions.append("Mayormente amistosos (-0.15)")
    elif avg_cw < 0.70:
        score -= 0.05
        deductions.append("Calidad competición baja (-0.05)")
    elif avg_cw > 0.85:
        score += 0.03
        deductions.append("Alta calidad competición (+0.03)")

    # — Recencia de datos —
    if home_recent5 < 2 or away_recent5 < 2:
        score -= 0.08
        warnings.append("Los datos más recientes disponibles superan los 12 meses de antigüedad")
        deductions.append("Datos no recientes (-0.08)")

    # — Incertidumbre del modelo —
    probs = context.get("adjusted_probabilities") or poisson_result.get("probabilities", {})
    max_prob = max(probs.get("home_win", 0), probs.get("draw", 0), probs.get("away_win", 0))
    if max_prob < 0.38:
        score -= 0.05
        warnings.append("Partido extremadamente equilibrado — alta incertidumbre en todas las opciones")
        deductions.append("Alta incertidumbre (-0.05)")

    # — Calidad de las fuentes en vivo (orquestador de scraping) —
    if scraped_quality is not None:
        if scraped_quality < 0.30:
            score -= 0.15
            warnings.append("Fuentes en vivo limitadas — análisis basado principalmente en ranking FIFA")
            deductions.append("Calidad de fuentes baja (-0.15)")
        elif scraped_quality >= 0.70:
            score += 0.05
            deductions.append("Fuentes en vivo sólidas (+0.05)")

    final = round(max(0.40, min(0.95, score)), 3)

    total_dp = (
        len(home_finished) + len(away_finished) + h2h_total
        + home_form.get("matches_used", 0) + away_form.get("matches_used", 0)
    )

    logger.debug("[Confidence] score=%.3f min_matches=%d h2h=%d avg_cw=%.2f",
                 final, min_matches, h2h_total, avg_cw)

    return {
        "score":            final,
        "percentage":       round(final * 100, 1),
        "warnings":         warnings,
        "deductions_log":   deductions,
        "total_data_points": total_dp,
        "data_quality": {
            "home_match_count": len(home_finished),
            "away_match_count": len(away_finished),
            "min_matches":      min_matches,
            "h2h_available":    h2h_total,
            "avg_comp_quality": round(avg_cw, 2),
            "home_recent_5":    home_recent5,
            "away_recent_5":    away_recent5,
        },
    }
