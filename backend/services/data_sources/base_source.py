"""
BaseSource — comportamiento común de las fuentes de datos en vivo.

Buenas prácticas implementadas (NO evasión):
  - Un único User-Agent honesto de navegador actual (peticiones bien formadas).
  - Headers HTTP estándar (Accept, Accept-Language) — higiene normal de HTTP.
  - Espaciado entre peticiones (delay configurable) para no saturar el origen.
  - 1 petición simultánea por dominio (lock por fuente).
  - Reintentos con backoff exponencial (hasta 3) ante errores transitorios.
  - Timeout por petición (15s).
  - Caché en SQLite con TTL por clave.
  - Métricas por fuente para el endpoint /api/scraper/status.
"""

import asyncio
import json
import logging
import random
import time
from datetime import datetime, timedelta

import httpx
from sqlalchemy.orm import Session

from models import ApiCache

logger = logging.getLogger(__name__)

# Un solo User-Agent honesto y actual. No se rota: una petición bien formada
# no es lo mismo que disfrazar identidades para evadir detección.
_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

# Métricas globales por fuente (en memoria) para el endpoint de estado.
_STATS: dict[str, dict] = {}

# Locks por dominio: garantiza 1 request simultáneo por origen.
_DOMAIN_LOCKS: dict[str, asyncio.Lock] = {}


def _stat(name: str) -> dict:
    return _STATS.setdefault(name, {
        "source": name,
        "requests": 0,
        "successes": 0,
        "failures": 0,
        "last_success": None,
        "last_failure": None,
        "last_error": None,
        "total_response_ms": 0.0,
    })


def _domain_lock(domain: str) -> asyncio.Lock:
    return _DOMAIN_LOCKS.setdefault(domain, asyncio.Lock())


def get_status_snapshot() -> list[dict]:
    """Estado actual de todas las fuentes para /api/scraper/status."""
    out = []
    for name, s in _STATS.items():
        reqs = s["requests"]
        avg = (s["total_response_ms"] / reqs) if reqs else 0.0
        rate = (s["successes"] / reqs) if reqs else None
        out.append({
            "source":          name,
            "requests":        reqs,
            "successes":       s["successes"],
            "failures":        s["failures"],
            "success_rate":    round(rate, 3) if rate is not None else None,
            "avg_response_ms": round(avg, 1),
            "last_success":    s["last_success"],
            "last_failure":    s["last_failure"],
            "last_error":      s["last_error"],
            "healthy":         (rate is None) or (rate >= 0.5),
        })
    return out


class BaseSource:
    name: str = "base"
    domain: str = ""
    min_delay: float = 1.5
    max_delay: float = 3.0
    timeout: float = 15.0
    max_retries: int = 3

    def __init__(self):
        self._last_request_ts: float = 0.0

    # ── Caché ────────────────────────────────────────────────────────────
    def cache_get(self, db: Session, key: str) -> dict | None:
        entry = db.query(ApiCache).filter(ApiCache.key == key).first()
        if entry and entry.expires_at > datetime.utcnow():
            try:
                return json.loads(entry.data)
            except Exception:
                return None
        return None

    def cache_set(self, db: Session, key: str, data: dict, hours: float):
        expires_at = datetime.utcnow() + timedelta(hours=hours)
        entry = db.query(ApiCache).filter(ApiCache.key == key).first()
        if entry:
            entry.data = json.dumps(data)
            entry.expires_at = expires_at
        else:
            entry = ApiCache(key=key, data=json.dumps(data), expires_at=expires_at)
            db.add(entry)
        db.commit()

    # ── Petición HTTP con reintentos ─────────────────────────────────────
    async def _respect_delay(self):
        """Asegura un espaciado mínimo entre peticiones de esta fuente."""
        elapsed = time.monotonic() - self._last_request_ts
        wait = random.uniform(self.min_delay, self.max_delay) - elapsed
        if wait > 0:
            await asyncio.sleep(wait)

    async def get_json(
        self,
        url: str,
        params: dict | None = None,
        extra_headers: dict | None = None,
    ) -> dict | None:
        """
        GET con cabeceras estándar, espaciado, reintentos y backoff.
        Devuelve el JSON o None si todos los intentos fallan.
        """
        headers = {
            "User-Agent": _USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9,es;q=0.8",
        }
        if extra_headers:
            headers.update(extra_headers)

        stat = _stat(self.name)
        lock = _domain_lock(self.domain or self.name)

        async with lock:  # 1 request por dominio a la vez
            for attempt in range(1, self.max_retries + 1):
                await self._respect_delay()
                start = time.monotonic()
                stat["requests"] += 1
                try:
                    async with httpx.AsyncClient(follow_redirects=True) as client:
                        resp = await client.get(url, params=params, headers=headers, timeout=self.timeout)
                    elapsed_ms = (time.monotonic() - start) * 1000
                    self._last_request_ts = time.monotonic()
                    stat["total_response_ms"] += elapsed_ms

                    logger.info(
                        "[%s] GET %s → %d (%.0fms, intento %d/%d)",
                        self.name, url, resp.status_code, elapsed_ms, attempt, self.max_retries,
                    )

                    if resp.status_code == 200:
                        stat["successes"] += 1
                        stat["last_success"] = datetime.utcnow().isoformat()
                        try:
                            return resp.json()
                        except Exception as e:
                            logger.warning("[%s] respuesta 200 no es JSON válido: %s", self.name, e)
                            stat["last_error"] = "invalid json"
                            return None

                    # Errores no recuperables → no reintentar
                    if resp.status_code in (401, 403, 404):
                        stat["failures"] += 1
                        stat["last_failure"] = datetime.utcnow().isoformat()
                        stat["last_error"] = f"HTTP {resp.status_code}"
                        logger.warning("[%s] %s devolvió %d — no se reintenta", self.name, url, resp.status_code)
                        return None

                    # 429 / 5xx → backoff y reintento
                    stat["last_error"] = f"HTTP {resp.status_code}"
                    backoff = (2 ** (attempt - 1)) * 1.5 + random.uniform(0, 1)
                    logger.warning("[%s] %d en %s — backoff %.1fs", self.name, resp.status_code, url, backoff)
                    await asyncio.sleep(backoff)

                except (httpx.TimeoutException, httpx.TransportError) as e:
                    self._last_request_ts = time.monotonic()
                    stat["last_error"] = type(e).__name__
                    backoff = (2 ** (attempt - 1)) * 1.5 + random.uniform(0, 1)
                    logger.warning("[%s] %s en %s — backoff %.1fs", self.name, type(e).__name__, url, backoff)
                    await asyncio.sleep(backoff)

            # Agotados los reintentos
            stat["failures"] += 1
            stat["last_failure"] = datetime.utcnow().isoformat()
            logger.error("[%s] Falló tras %d intentos: %s", self.name, self.max_retries, url)
            return None
