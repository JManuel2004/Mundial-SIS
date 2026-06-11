"""
Router del modelo estadístico — expone métricas de calibración.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from database import get_db
from services.model_validator import get_model_accuracy

router = APIRouter(prefix="/api/model", tags=["model"])


@router.get("/accuracy")
def model_accuracy(db: Session = Depends(get_db)):
    """
    Devuelve las métricas de calibración del modelo Dixon-Coles.

    Incluye Brier Score promedio, tasa de aciertos directos y
    calidad de calibración para todas las predicciones con resultado conocido.
    """
    return get_model_accuracy(db)
