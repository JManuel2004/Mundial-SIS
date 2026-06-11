"""
Validador del modelo — calcula el Brier Score para calibración.

El Brier Score mide la precisión de las predicciones probabilísticas:
    BS = (1/N) × Σ(predicted - actual)²

Donde:
    - predicted = probabilidad asignada al resultado correcto
    - actual    = 1 si ocurrió, 0 si no

Valores de referencia:
    BS < 0.20 → modelo bien calibrado
    BS < 0.25 → aceptable
    BS > 0.30 → modelo con problemas de calibración

Este módulo también persiste las predicciones antes del partido para
poder calcular el BS cuando se conozca el resultado.
"""

import json
import logging
from datetime import datetime
from sqlalchemy.orm import Session
from models import Prediction, Match

logger = logging.getLogger(__name__)

MODEL_VERSION = "dixon-coles-v1.0"


def save_prediction(
    db: Session,
    match_id: str,
    probabilities: dict,
    confidence_score: float,
) -> Prediction:
    """
    Persiste la predicción del modelo antes del partido.

    Se guarda con actual_result=None y brier_score=None hasta que
    el partido termine y se ejecute update_brier_score().
    """
    existing = db.query(Prediction).filter(
        Prediction.match_id == match_id,
        Prediction.model_version == MODEL_VERSION,
    ).first()

    if existing:
        existing.predicted_home_win_prob  = probabilities.get("home_win")
        existing.predicted_draw_prob      = probabilities.get("draw")
        existing.predicted_away_win_prob  = probabilities.get("away_win")
        existing.predicted_over25_prob    = probabilities.get("over_25")
        existing.predicted_bts_prob       = probabilities.get("bts")
        existing.confidence_score         = confidence_score
        db.commit()
        return existing

    pred = Prediction(
        match_id               = match_id,
        predicted_home_win_prob = probabilities.get("home_win"),
        predicted_draw_prob     = probabilities.get("draw"),
        predicted_away_win_prob = probabilities.get("away_win"),
        predicted_over25_prob   = probabilities.get("over_25"),
        predicted_bts_prob      = probabilities.get("bts"),
        confidence_score        = confidence_score,
        model_version           = MODEL_VERSION,
    )
    db.add(pred)
    db.commit()
    db.refresh(pred)
    logger.info("[Validator] Prediction saved for match_id=%s", match_id)
    return pred


def _compute_brier(home_prob: float, draw_prob: float, away_prob: float, result: str) -> float:
    """
    Calcula el Brier Score de un único partido.

    Brier Score multiclase:
        BS = Σ(p_i - o_i)² / 3
    donde o_i=1 si ese resultado ocurrió, 0 en caso contrario.
    """
    actual_home  = 1.0 if result == "1" else 0.0
    actual_draw  = 1.0 if result == "X" else 0.0
    actual_away  = 1.0 if result == "2" else 0.0

    bs = (
        (home_prob - actual_home) ** 2 +
        (draw_prob - actual_draw) ** 2 +
        (away_prob - actual_away) ** 2
    ) / 3.0

    return round(bs, 4)


def update_brier_scores(db: Session) -> int:
    """
    Actualiza el Brier Score para todas las predicciones con resultado ya disponible.

    Busca partidos FINISHED que tengan predicciones sin Brier Score calculado,
    determina el resultado real y actualiza el registro.

    Retorna el número de predicciones actualizadas.
    """
    preds = db.query(Prediction).filter(
        Prediction.brier_score == None,
        Prediction.predicted_home_win_prob != None,
    ).all()

    updated = 0
    for pred in preds:
        match = db.query(Match).filter(Match.id == pred.match_id).first()
        if not match or match.status != "FINISHED":
            continue
        if match.home_score is None or match.away_score is None:
            continue

        if match.home_score > match.away_score:
            actual = "1"
        elif match.home_score == match.away_score:
            actual = "X"
        else:
            actual = "2"

        bs = _compute_brier(
            pred.predicted_home_win_prob or 0.0,
            pred.predicted_draw_prob     or 0.0,
            pred.predicted_away_win_prob or 0.0,
            actual,
        )

        pred.actual_result = actual
        pred.brier_score   = bs
        updated += 1

    if updated > 0:
        db.commit()
        logger.info("[Validator] Updated Brier Score for %d predictions", updated)

    return updated


def get_model_accuracy(db: Session) -> dict:
    """
    Devuelve métricas de calibración del modelo.

    Calcula:
        - Brier Score promedio global
        - Brier Score por rango de confianza
        - Distribución de resultados reales vs predichos
        - Nº total de predicciones y con resultado
    """
    # Actualizar Brier Scores pendientes antes de calcular
    update_brier_scores(db)

    all_preds = db.query(Prediction).filter(
        Prediction.model_version == MODEL_VERSION,
    ).all()

    scored = [p for p in all_preds if p.brier_score is not None]

    if not scored:
        return {
            "model_version":      MODEL_VERSION,
            "total_predictions":  len(all_preds),
            "scored_predictions": 0,
            "avg_brier_score":    None,
            "calibration_label":  "Sin datos suficientes para evaluar",
            "correct_picks":      None,
            "correct_rate":       None,
        }

    avg_bs = sum(p.brier_score for p in scored) / len(scored)

    if avg_bs < 0.20:
        calibration = "Excelente"
    elif avg_bs < 0.25:
        calibration = "Buena"
    elif avg_bs < 0.30:
        calibration = "Aceptable"
    else:
        calibration = "Mejorable"

    # Predicciones donde el modelo eligió el resultado correcto (prob > 0.50)
    def top_pick(p: Prediction) -> str:
        opts = {
            "1": p.predicted_home_win_prob or 0,
            "X": p.predicted_draw_prob     or 0,
            "2": p.predicted_away_win_prob or 0,
        }
        return max(opts, key=opts.get)

    correct = sum(1 for p in scored if top_pick(p) == p.actual_result)
    correct_rate = round(correct / len(scored), 3) if scored else None

    return {
        "model_version":      MODEL_VERSION,
        "total_predictions":  len(all_preds),
        "scored_predictions": len(scored),
        "avg_brier_score":    round(avg_bs, 4),
        "calibration_label":  calibration,
        "correct_picks":      correct,
        "correct_rate":       correct_rate,
        "note": (
            f"Brier Score promedio: {round(avg_bs, 4)} | "
            f"Aciertos directos: {correct}/{len(scored)} ({round((correct/len(scored))*100, 1)}%)"
            if scored else ""
        ),
    }
