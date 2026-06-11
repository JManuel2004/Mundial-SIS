# ScoutBet — Análisis estadístico del Mundial 2026

Aplicación web para análisis de partidos del Mundial 2026 con un motor
estadístico propio (sin IA externa): modelo **Dixon-Coles**, forma ponderada
por calidad de rival, prior bayesiano basado en ranking FIFA y narrativa
generada por plantillas.

> Solo con fines informativos. El fútbol es impredecible — ningún modelo
> garantiza resultados.

## Arquitectura

- **Backend:** FastAPI + SQLAlchemy + SQLite
- **Frontend:** React + Vite + Tailwind CSS
- **Motor estadístico:**
  - `poisson_engine` — Dixon-Coles con matriz de marcadores
  - `form_engine` — forma con decaimiento temporal + calidad de rival
  - `context_engine` — necesidad de resultado, H2H psicológico, presión
  - `confidence_engine` — score de confianza por calidad de datos
  - `narrative_engine` — banco de frases (sin IA)
  - `analysis_engine` — orquestador + prior bayesiano FIFA
  - `model_validator` — Brier Score
- **Fuentes de datos en vivo:**
  - API-Football (api-sports.io) — historial real + H2H (fuente primaria)
  - Sofascore (secundaria), ranking FIFA, fallback estático por ranking

## Puesta en marcha

### Backend
```bash
cd backend
python -m venv venv && venv\Scripts\activate   # Windows
pip install -r requirements.txt
copy .env.example .env                          # y rellena tus claves
python -m uvicorn main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Abre http://localhost:5173

## Endpoints

- `GET /api/matches` — partidos del Mundial 2026
- `GET /api/analysis/{match_id}` — análisis completo de un partido
- `GET /api/model/accuracy` — calibración del modelo (Brier Score)
- `GET /api/scraper/status` — estado de las fuentes de datos
- `GET /api/health` — healthcheck

Documentación interactiva: http://localhost:8000/docs

## Variables de entorno

Ver `backend/.env.example`. Necesitas claves gratuitas de
[football-data.org](https://www.football-data.org/) y
[API-Football](https://www.api-football.com/).

El archivo `backend/.env` está en `.gitignore` y **no debe subirse**.
