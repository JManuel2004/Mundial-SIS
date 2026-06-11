"""
Router de diagnóstico de fuentes de datos.

Expone el estado en tiempo real de cada fuente (Sofascore, FIFA):
último éxito/fallo, tasa de éxito y tiempo medio de respuesta.
"""

from fastapi import APIRouter
from services.data_sources.base_source import get_status_snapshot

router = APIRouter(prefix="/api/scraper", tags=["scraper"])


@router.get("/status")
def scraper_status():
    sources = get_status_snapshot()
    healthy = sum(1 for s in sources if s["healthy"])
    return {
        "sources":        sources,
        "total_sources":  len(sources),
        "healthy_sources": healthy,
        "overall_healthy": len(sources) == 0 or healthy > 0,
    }
