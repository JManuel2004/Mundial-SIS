"""
Motor de análisis — orquestador principal del pipeline estadístico.

Integra todos los motores en secuencia, con aislamiento de fallos:
cada motor falla de forma independiente sin abortar el pipeline completo.

Pipeline:
    1. form_engine      → índice de forma ponderado (home + away)
    2. poisson_engine   → goles esperados, matriz de marcadores, probabilidades
    3. context_engine   → ajuste situacional de probabilidades
    4. confidence_engine → score de confianza del análisis
    5. narrative_engine → texto en prosa del análisis
    6. model_validator  → persistir predicción para calibración posterior

El resultado final es el diccionario que devuelve el endpoint /api/analysis/{match_id}
"""

import logging
import traceback
from datetime import datetime
from sqlalchemy.orm import Session

from services.poisson_engine    import run_poisson_engine
from services.form_engine       import compute_weighted_form
from services.context_engine    import compute_context
from services.confidence_engine import compute_confidence
from services.narrative_engine  import generate_narrative
from services import model_validator
from services.team_strengths    import get_avg_goals_from_strength, get_form_index_from_strength
from services.data_sources.fifa_source import static_rank, static_points
from models import TeamModelParams

logger = logging.getLogger(__name__)

_MODEL_VERSION = model_validator.MODEL_VERSION


def _safe(fn, fallback, *args, label="?", **kwargs):
    """Ejecuta fn y retorna fallback si falla, sin interrumpir el pipeline."""
    try:
        return fn(*args, **kwargs)
    except Exception as exc:
        logger.error("[AnalysisEngine] %s falló: %s", label, exc)
        logger.debug(traceback.format_exc())
        return fallback


def _factor_scored(opp_rank: int) -> float:
    """
    Cuánto vale un gol marcado según la calidad defensiva del rival.
    Marcar a un top-10 cuenta como más; marcar a un débil cuenta como menos.
    """
    if opp_rank <= 10:
        return 1.30
    if opp_rank <= 20:
        return 1.15
    if opp_rank <= 40:
        return 1.00
    if opp_rank <= 60:
        return 0.90
    return 0.80


def _factor_conceded(opp_rank: int) -> float:
    """
    Cuánto pesa un gol encajado según el rival.
    Encajar a un top-10 es excusable; encajar a un débil es alarmante.
    """
    if opp_rank <= 10:
        return 0.85
    if opp_rank <= 20:
        return 0.92
    if opp_rank <= 40:
        return 1.00
    if opp_rank <= 60:
        return 1.10
    return 1.20


def _fifa_prior(home_pts: float, away_pts: float, home_rank: int, away_rank: int) -> dict:
    """
    Prior 1X2 derivado del ranking FIFA (modelo tipo Elo sobre puntos FIFA).

    p_home_raw = 1 / (1 + 10^(-(home_pts - away_pts)/250))
    El empate se reduce a medida que crece la diferencia de nivel.
    """
    if home_pts and away_pts and home_pts > 0 and away_pts > 0:
        diff = home_pts - away_pts
    else:
        # Sin puntos: aproximar desde el ranking (~8 pts por puesto)
        diff = (away_rank - home_rank) * 8.0

    p_home_raw = 1.0 / (1.0 + 10 ** (-diff / 250.0))
    draw = 0.26 - min(0.10, abs(diff) / 250.0 * 0.06)
    draw = max(0.16, draw)

    return {
        "home_win": p_home_raw * (1 - draw),
        "draw":     draw,
        "away_win": (1 - p_home_raw) * (1 - draw),
    }


def _apply_fifa_prior(
    probs: dict,
    home_rank: int | None, away_rank: int | None,
    home_pts: float | None, away_pts: float | None,
    home_n: int, away_n: int,
    min_quality: float | None,
) -> dict:
    """
    Mezcla bayesiana de las probabilidades del modelo con el prior FIFA.

    - El peso del modelo crece con la cantidad y calidad de datos en vivo:
      con ≥8 partidos de alta calidad el modelo domina (peso máx. 0.85, se
      mantiene un 15% de anclaje FIFA).
    - Techo: si el favorito está fuera del top 15 y su rival es top 10,
      su probabilidad de victoria se limita al 60% salvo que tenga ≥8
      partidos recientes de buena calidad.
    """
    if home_rank is None or away_rank is None:
        return probs

    prior = _fifa_prior(home_pts or 0.0, away_pts or 0.0, home_rank, away_rank)

    n = min(home_n or 0, away_n or 0)
    q = min_quality if min_quality is not None else 0.40
    w_model = max(0.0, min(0.85, (n / 8.0) * (q / 0.60)))

    p = {
        k: w_model * probs.get(k, 0.0) + (1 - w_model) * prior[k]
        for k in ("home_win", "draw", "away_win")
    }
    s = p["home_win"] + p["draw"] + p["away_win"]
    if s > 0:
        for k in p:
            p[k] /= s

    # Techo anti-incoherencia
    if p["home_win"] >= p["away_win"]:
        fav, other = "home_win", "away_win"
        fav_rank, opp_rank, fav_n = home_rank, away_rank, home_n or 0
    else:
        fav, other = "away_win", "home_win"
        fav_rank, opp_rank, fav_n = away_rank, home_rank, away_n or 0

    if fav_rank > 15 and opp_rank <= 10:
        strong_data = fav_n >= 8 and (min_quality or 0) >= 0.60
        if not strong_data and p[fav] > 0.60:
            excess = p[fav] - 0.60
            p[fav] = 0.60
            p[other] += excess * 0.60
            p["draw"] += excess * 0.40
            logger.info(
                "[AnalysisEngine] Prior FIFA: favorito fuera del top15 (rank %d) vs top10 "
                "(rank %d) limitado a 60%%", fav_rank, opp_rank,
            )

    out = dict(probs)
    out["home_win"] = round(p["home_win"], 4)
    out["draw"]     = round(p["draw"], 4)
    out["away_win"] = round(p["away_win"], 4)
    return out


def _build_stats_for_poisson(matches_data: dict, team_id: int, team_name: str = "") -> dict:
    """
    Extrae avg_goals_scored/conceded ponderados por la fortaleza del rival.

    Cada gol se escala según el ranking FIFA del oponente, de modo que golear
    a rivales débiles no infla el ataque y encajar a rivales fuertes no hunde
    la defensa. Sin partidos disponibles → fortaleza estática FIFA.
    """
    finished = [m for m in (matches_data.get("matches") or []) if m.get("status") == "FINISHED"]

    if not finished:
        if team_name:
            static = get_avg_goals_from_strength(team_name)
            logger.info(
                "[AnalysisEngine] %s: 0 partidos API → usando fortaleza estática "
                "(avg_scored=%.2f avg_conceded=%.2f)",
                team_name, static["avg_goals_scored"], static["avg_goals_conceded"],
            )
            return static
        return {"avg_goals_scored": 1.35, "avg_goals_conceded": 1.35}

    adj_scored = 0.0
    adj_conceded = 0.0
    count = 0

    for m in finished[-12:]:
        home_id = (m.get("homeTeam") or {}).get("id")
        ft = (m.get("score") or {}).get("fullTime") or {}
        hg = ft.get("home") or 0
        ag = ft.get("away") or 0
        if team_id == home_id:
            scored, conceded = hg, ag
            opp = (m.get("awayTeam") or {})
        else:
            scored, conceded = ag, hg
            opp = (m.get("homeTeam") or {})

        opp_rank = static_rank(opp.get("name", ""))
        adj_scored   += scored   * _factor_scored(opp_rank)
        adj_conceded += conceded * _factor_conceded(opp_rank)
        count += 1

    if count == 0:
        return get_avg_goals_from_strength(team_name) if team_name else {"avg_goals_scored": 1.35, "avg_goals_conceded": 1.35}

    return {
        "avg_goals_scored":   round(adj_scored / count, 3),
        "avg_goals_conceded": round(adj_conceded / count, 3),
    }


def _persist_team_params(
    db: Session,
    team_name: str,
    attack: float,
    defense: float,
    form_index: float,
) -> None:
    """Guarda o actualiza los parámetros del modelo para un equipo."""
    try:
        existing = db.query(TeamModelParams).filter(
            TeamModelParams.team_name == team_name
        ).first()
        if existing:
            existing.attack_strength  = attack
            existing.defense_strength = defense
            existing.form_index       = form_index
            existing.calculated_at    = datetime.utcnow()
        else:
            db.add(TeamModelParams(
                team_name        = team_name,
                attack_strength  = attack,
                defense_strength = defense,
                form_index       = form_index,
            ))
        db.commit()
    except Exception as exc:
        logger.warning("[AnalysisEngine] No se pudo persistir TeamModelParams: %s", exc)


def run_analysis(
    match_id: str,
    home_team: str,
    away_team: str,
    home_team_id: int,
    away_team_id: int,
    home_team_code: str | None,
    away_team_code: str | None,
    stage: str,
    home_matches: dict,
    away_matches: dict,
    h2h: dict,
    home_standing: dict | None,
    away_standing: dict | None,
    db: Session,
    home_data_quality: float | None = None,
    away_data_quality: float | None = None,
    home_sources: list | None = None,
    away_sources: list | None = None,
    home_fifa_rank: int | None = None,
    away_fifa_rank: int | None = None,
    home_fifa_points: float | None = None,
    away_fifa_points: float | None = None,
) -> dict:
    """
    Punto de entrada del motor de análisis.

    Recibe todos los datos crudos de la API y devuelve el análisis completo
    listo para serializar en el endpoint.
    """
    logger.info("[AnalysisEngine] Analizando %s vs %s (match_id=%s)", home_team, away_team, match_id)

    # ── 1. Forma ponderada ──────────────────────────────────────────────────
    def _fallback_form(team_name: str) -> dict:
        fi = get_form_index_from_strength(team_name)
        logger.info("[AnalysisEngine] %s: usando forma estática FIFA (form_index=%.1f)", team_name, fi)
        return {"form_index": fi, "matches_used": 0, "avg_comp_weight": 0.85, "weighted_breakdown": []}

    home_form = _safe(
        compute_weighted_form, _fallback_form(home_team),
        home_matches, home_team_id,
        label="form_home",
    )
    away_form = _safe(
        compute_weighted_form, _fallback_form(away_team),
        away_matches, away_team_id,
        label="form_away",
    )

    # If form engine returned default 50.0 (no API data), upgrade to FIFA-based index
    if home_form["matches_used"] == 0 and home_form["form_index"] == 50.0:
        home_form = _fallback_form(home_team)
    if away_form["matches_used"] == 0 and away_form["form_index"] == 50.0:
        away_form = _fallback_form(away_team)

    # ── 2. Motor Poisson / Dixon-Coles ─────────────────────────────────────
    home_stats = _build_stats_for_poisson(home_matches, home_team_id, home_team)
    away_stats = _build_stats_for_poisson(away_matches, away_team_id, away_team)

    poisson_result = _safe(
        run_poisson_engine,
        {
            "lambda_home": 1.35, "lambda_away": 1.35,
            "home_attack": 1.0, "home_defense": 1.0,
            "away_attack": 1.0, "away_defense": 1.0,
            "probabilities": {"home_win": 0.40, "draw": 0.28, "away_win": 0.32,
                              "over_25": 0.50, "under_25": 0.50, "bts": 0.50, "no_bts": 0.50},
            "top_scores": [],
        },
        home_stats, away_stats,
        home_team_code=home_team_code,
        away_team_code=away_team_code,
        label="poisson",
    )

    # ── 3. Motor de contexto ───────────────────────────────────────────────
    context = _safe(
        compute_context,
        {
            "home_need": "neutro", "away_need": "neutro",
            "home_need_label": "", "away_need_label": "",
            "h2h_description": "", "h2h_bonus_home": 0.0, "h2h_bonus_away": 0.0,
            "is_knockout": False, "form_differential": 0.0,
            "adjusted_probabilities": poisson_result["probabilities"],
        },
        home_team, away_team,
        h2h, home_standing, away_standing,
        stage,
        poisson_result["probabilities"],
        home_form, away_form,
        label="context",
    )

    final_probs = context.get("adjusted_probabilities") or poisson_result["probabilities"]

    # ── 3b. Prior bayesiano FIFA (ancla por nivel del rival) ───────────────
    qualities = [q for q in (home_data_quality, away_data_quality) if q is not None]
    min_quality = min(qualities) if qualities else None

    # Puntos FIFA: usar los pasados o derivarlos del ranking estático
    h_pts = home_fifa_points if home_fifa_points is not None else static_points(home_team)
    a_pts = away_fifa_points if away_fifa_points is not None else static_points(away_team)
    h_rank = home_fifa_rank if home_fifa_rank is not None else static_rank(home_team)
    a_rank = away_fifa_rank if away_fifa_rank is not None else static_rank(away_team)

    final_probs = _safe(
        _apply_fifa_prior, final_probs,
        final_probs, h_rank, a_rank, h_pts, a_pts,
        home_form.get("matches_used", 0), away_form.get("matches_used", 0), min_quality,
        label="fifa_prior",
    )
    # Reflejar el ajuste también en el contexto (lo usan confianza y narrativa)
    context["adjusted_probabilities"] = final_probs

    # ── 4. Confianza del análisis ─────────────────────────────────────────

    confidence = _safe(
        compute_confidence,
        {"score": 0.65, "percentage": 65.0, "warnings": [], "deductions_log": [], "total_data_points": 0,
         "data_quality": {}},
        home_matches, away_matches, h2h, home_form, away_form, poisson_result, context,
        scraped_quality=min_quality,
        label="confidence",
    )

    # ── 5. Narrativa ──────────────────────────────────────────────────────
    narrative = _safe(
        generate_narrative,
        f"Análisis estadístico de {home_team} vs {away_team} generado con el modelo Dixon-Coles.",
        home_team, away_team,
        poisson_result, home_form, away_form, context, confidence,
        label="narrative",
    )

    # ── 6. Persistir predicción y parámetros ──────────────────────────────
    if db:
        _safe(
            model_validator.save_prediction,
            None,
            db, match_id, final_probs, confidence["score"],
            label="save_prediction",
        )
        _persist_team_params(
            db, home_team,
            poisson_result["home_attack"], poisson_result["home_defense"],
            home_form["form_index"],
        )
        _persist_team_params(
            db, away_team,
            poisson_result["away_attack"], poisson_result["away_defense"],
            away_form["form_index"],
        )

    # ── Determinar apuesta de valor ────────────────────────────────────────
    hw = final_probs.get("home_win", 0.33)
    dr = final_probs.get("draw", 0.33)
    aw = final_probs.get("away_win", 0.33)
    over = final_probs.get("over_25", 0.50)
    bts  = final_probs.get("bts", 0.50)

    best_result_prob = max(hw, dr, aw)
    if best_result_prob == hw:
        best_bet = f"Victoria {home_team}"
        best_bet_prob = hw
    elif best_result_prob == aw:
        best_bet = f"Victoria {away_team}"
        best_bet_prob = aw
    else:
        best_bet = "Empate"
        best_bet_prob = dr

    # Mercado de valor: si Over/Under o BTS tienen probabilidad > 0.65 → recomendar
    value_bet = None
    if over >= 0.65:
        value_bet = f"Over 2.5 goles ({round(over*100)}%)"
    elif over <= 0.35:
        value_bet = f"Under 2.5 goles ({round((1-over)*100)}%)"
    elif bts >= 0.65:
        value_bet = f"Ambos anotan - GG ({round(bts*100)}%)"

    risk_level = (
        "BAJO" if best_result_prob >= 0.60 and confidence["score"] >= 0.75 else
        "ALTO" if best_result_prob < 0.40 or confidence["score"] < 0.60 else
        "MEDIO"
    )

    key_factors = []
    fd = context.get("form_differential", 0)
    if abs(fd) > 15:
        leader = home_team if fd > 0 else away_team
        key_factors.append(f"Ventaja de forma: {leader} ({abs(fd):.0f} puntos de diferencia)")
    if context.get("h2h_bonus_home", 0) > 0:
        key_factors.append(f"Dominio histórico de {home_team} en el H2H")
    elif context.get("h2h_bonus_away", 0) > 0:
        key_factors.append(f"Dominio histórico de {away_team} en el H2H")
    if context.get("home_need") == "debe_ganar":
        key_factors.append(f"{home_team} necesita ganar a toda costa")
    if context.get("away_need") == "debe_ganar":
        key_factors.append(f"{away_team} no puede permitirse otra derrota")
    if context.get("is_knockout"):
        key_factors.append("Partido de eliminatoria — el empate activa prórroga/penales")
    if confidence["score"] < 0.65:
        key_factors.append("⚠ Datos limitados — mayor incertidumbre en el análisis")

    if not key_factors:
        key_factors.append("Partido sin condicionantes situacionales destacados")

    result = {
        # Metadatos
        "match_id":       match_id,
        "home_team":      home_team,
        "away_team":      away_team,
        "model_version":  _MODEL_VERSION,
        "ai_powered":     False,

        # Procedencia de los datos (para badges en el frontend)
        "data_sources":   sorted(set((home_sources or []) + (away_sources or []))),
        "data_quality":   round(min_quality, 2) if min_quality is not None else None,
        "low_data":       (min_quality is not None and min_quality < 0.30),
        "home_fifa_rank": home_fifa_rank,
        "away_fifa_rank": away_fifa_rank,

        # Probabilidades finales (ajustadas por contexto)
        "probabilities": {
            "home_win": round(hw, 4),
            "draw":     round(dr, 4),
            "away_win": round(aw, 4),
            "over_25":  round(over, 4),
            "under_25": round(1.0 - over, 4),
            "bts":      round(bts, 4),
            "no_bts":   round(1.0 - bts, 4),
        },

        # Goles esperados
        "expected_goals": {
            "home": poisson_result["lambda_home"],
            "away": poisson_result["lambda_away"],
        },

        # Marcadores más probables (para la heatmap)
        "top_scores": poisson_result.get("top_scores", []),

        # Parámetros del modelo
        "model_params": {
            "home_attack":    poisson_result["home_attack"],
            "home_defense":   poisson_result["home_defense"],
            "away_attack":    poisson_result["away_attack"],
            "away_defense":   poisson_result["away_defense"],
        },

        # Forma
        "home_form_index": home_form["form_index"],
        "away_form_index": away_form["form_index"],
        "home_form_matches": home_form["matches_used"],
        "away_form_matches": away_form["matches_used"],

        # Confianza
        "analysis_confidence": confidence["score"],
        "confidence_percentage": confidence["percentage"],
        "confidence_warnings": confidence["warnings"],
        "data_quality": confidence["data_quality"],

        # Contexto situacional
        "home_need_label": context.get("home_need_label", ""),
        "away_need_label": context.get("away_need_label", ""),
        "h2h_description": context.get("h2h_description", ""),
        "is_knockout":     context.get("is_knockout", False),
        "form_differential": context.get("form_differential", 0),

        # Análisis narrativo
        "analysis_narrative": narrative,

        # Recomendación de apuestas
        "best_bet":         best_bet,
        "best_bet_prob":    round(best_result_prob, 4),
        "value_bet":        value_bet,
        "risk_level":       risk_level,
        "key_factors":      key_factors,
    }

    logger.info(
        "[AnalysisEngine] Análisis completo: P(1)=%.3f P(X)=%.3f P(2)=%.3f conf=%.2f risk=%s",
        hw, dr, aw, confidence["score"], risk_level,
    )

    return result
