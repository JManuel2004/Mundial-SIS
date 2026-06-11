import os
import logging
import asyncio
from dotenv import load_dotenv

load_dotenv()

# Configure logging before everything else
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    datefmt="%H:%M:%S",
)

# Fail fast if API key is missing
if not os.getenv("FOOTBALL_DATA_API_KEY"):
    raise RuntimeError("FOOTBALL_DATA_API_KEY no configurada. Revisa tu .env")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import init_db, SessionLocal
from routers import matches, analysis, model, scraper

app = FastAPI(title="Mundial 2026 - API de Análisis", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(matches.router)
app.include_router(analysis.router)
app.include_router(model.router)
app.include_router(scraper.router)


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "2.0.0", "engine": "dixon-coles-v1.0"}


@app.on_event("startup")
async def on_startup():
    init_db()
    # Launch background preload without blocking the server startup
    asyncio.create_task(_preload_task())


async def _preload_task():
    """
    Calentamiento ligero al arrancar: ranking FIFA (1 request, cacheado 24h).
    El historial de cada equipo se carga de forma perezosa en el primer análisis
    y queda cacheado, evitando saturar las fuentes al iniciar.
    """
    from services.data_sources.fifa_source import FifaSource
    db = SessionLocal()
    try:
        ranking = await FifaSource().fetch_ranking(db)
        n = len(ranking.get("ranking", {}))
        logging.getLogger(__name__).info(
            "[startup] Ranking FIFA listo (%d equipos, live=%s)", n, ranking.get("live"),
        )
    except Exception as e:
        logging.getLogger(__name__).error("Preload task failed: %s", e)
    finally:
        db.close()
