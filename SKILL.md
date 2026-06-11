---
name: mundial-2026-betting-analyzer
description: >
  Guía de arquitectura completa para el sistema de análisis de apuestas del Mundial 2026.
  Lee este archivo ANTES de crear cualquier archivo, módulo, componente, endpoint, modelo
  de base de datos, función de análisis o configuración. Toda decisión técnica debe ser
  consistente con lo definido aquí. Si algo no está cubierto, elige la opción más simple
  y coherente con el stack y principios ya definidos.
---

# Mundial 2026 — Sistema de Análisis de Apuestas

## Visión del producto

Web app que permite al usuario seleccionar un partido del Mundial 2026, obtener un análisis
estadístico exhaustivo de ambas selecciones, y recibir recomendaciones de apuesta claras
con nivel de confianza. El análisis es generado por un módulo de IA (Claude Sonnet) que
recibe los datos estructurados del backend y produce la recomendación final.

El sistema debe ser simple de desplegar (un solo comando), fácil de mantener, y preparado
para recibir el módulo de IA como paso posterior sin refactorización mayor.

---

## Stack fijo (no negociable)

| Capa | Tecnología |
|------|-----------|
| Frontend | React 18 + Vite + Tailwind CSS |
| Backend | Python 3.11+ + FastAPI |
| Base de datos | SQLite + SQLAlchemy (ORM) |
| Fuente de datos | football-data.org API v4 (gratuita) |
| Arranque | Script `start.sh` que levanta backend y frontend juntos |

**No usar:** Django, Flask, Next.js, Express, MongoDB, PostgreSQL, Redux, Axios (usar fetch nativo).

---

## Estructura de carpetas (obligatoria)

```
/
├── backend/
│   ├── main.py                  # Entry point FastAPI
│   ├── requirements.txt         # Dependencias Python
│   ├── database.py              # Configuración SQLite + SQLAlchemy
│   ├── models.py                # Modelos ORM (tablas)
│   ├── schemas.py               # Pydantic schemas (request/response)
│   ├── routers/
│   │   ├── matches.py           # Endpoints de partidos
│   │   └── analysis.py          # Endpoints de análisis
│   ├── services/
│   │   ├── football_api.py      # Cliente football-data.org
│   │   ├── stats_service.py     # Procesamiento de estadísticas
│   │   └── ai_service.py        # Stub para Claude Sonnet (a completar después)
│   └── .env                     # Variables de entorno (no commitear)
├── frontend/
│   ├── index.html
│   ├── vite.config.js
│   ├── tailwind.config.js
│   ├── package.json
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── components/
│       │   ├── MatchSelector.jsx      # Dropdown/lista de partidos
│       │   ├── MatchCard.jsx          # Tarjeta de partido seleccionado
│       │   ├── StatsPanel.jsx         # Panel de estadísticas comparadas
│       │   ├── TeamStats.jsx          # Stats de una selección
│       │   ├── BettingRecommendation.jsx  # Resultado del análisis
│       │   ├── ConfidenceBar.jsx      # Barra visual de confianza
│       │   └── LoadingSpinner.jsx
│       ├── services/
│       │   └── api.js               # Llamadas al backend (fetch)
│       └── hooks/
│           └── useAnalysis.js       # Hook principal de estado
├── .env.example
├── README.md
└── start.sh
```

---

## Backend: reglas que no se rompen

### Variables de entorno

El archivo `.env.example` debe contener exactamente:

```
FOOTBALL_DATA_API_KEY=tu_clave_aqui
DATABASE_URL=sqlite:///./mundial2026.db
BACKEND_PORT=8000
FRONTEND_PORT=5173
```

Nunca hardcodear la API key. Siempre leer desde `os.getenv()`. Si no existe la variable,
lanzar un error claro al arrancar: `"FOOTBALL_DATA_API_KEY no configurada. Revisa tu .env"`

### CORS

El backend debe permitir requests desde `http://localhost:5173` en desarrollo.
Configurar con `fastapi.middleware.cors.CORSMiddleware`.

### Endpoints obligatorios

```
GET  /api/matches              → Lista todos los partidos del Mundial 2026
GET  /api/matches/{match_id}   → Detalle de un partido específico
GET  /api/analysis/{match_id}  → Análisis completo + recomendación de apuesta
GET  /api/health               → { "status": "ok" } para verificar que el backend vive
```

### Estructura de respuesta del análisis (GET /api/analysis/{match_id})

```json
{
  "match": {
    "id": "string",
    "home_team": "string",
    "away_team": "string",
    "date": "ISO8601",
    "group": "string",
    "stage": "string"
  },
  "home_stats": {
    "team_name": "string",
    "last_5_results": ["W", "W", "D", "L", "W"],
    "last_5_goals_scored": [2, 1, 1, 0, 3],
    "last_5_goals_conceded": [0, 1, 1, 2, 1],
    "avg_goals_scored": 1.4,
    "avg_goals_conceded": 1.0,
    "win_rate": 0.6,
    "clean_sheets": 1,
    "form_points": 10
  },
  "away_stats": { "...igual que home_stats..." },
  "h2h": {
    "total_matches": 5,
    "home_wins": 2,
    "away_wins": 2,
    "draws": 1,
    "avg_goals_per_match": 2.4,
    "last_3_results": ["string"]
  },
  "betting_recommendation": {
    "result_1x2": {
      "recommendation": "1" | "X" | "2",
      "confidence": 0.72,
      "reasoning": "string"
    },
    "both_teams_score": {
      "recommendation": true | false,
      "confidence": 0.65,
      "reasoning": "string"
    },
    "over_under_2_5": {
      "recommendation": "over" | "under",
      "confidence": 0.58,
      "reasoning": "string"
    },
    "best_bet": {
      "market": "string",
      "pick": "string",
      "confidence": 0.72,
      "summary": "string"
    }
  },
  "data_source": "football-data.org",
  "analyzed_at": "ISO8601"
}
```

### Servicio de estadísticas (stats_service.py)

Este servicio recibe datos crudos de la API y calcula:

- **Forma reciente**: últimos 5 partidos de cada selección, independientemente del torneo.
  Calcular: partidos ganados, empatados, perdidos, goles a favor, goles en contra, puntos de forma.
- **Promedio de goles**: goles anotados y recibidos por partido (últimos 10 partidos).
- **H2H (Head to Head)**: todos los enfrentamientos disponibles entre las dos selecciones.
  Calcular: victorias de cada equipo, empates, promedio de goles por partido.
- **Modelo de recomendación simple** (sin IA, para que el sistema funcione autónomo):
  Usar un sistema de puntuación basado en los datos. Ver sección "Lógica de recomendación".

### Lógica de recomendación (sin IA)

Cuando el módulo de IA no esté configurado, el sistema debe generar recomendaciones
mediante este algoritmo:

**Score 1X2:**
- Puntos de forma del equipo local (últimos 5 partidos: W=3, D=1, L=0) → peso 40%
- Promedio goles anotados vs recibidos (diferencial) → peso 30%
- H2H (porcentaje de victorias) → peso 30%
- Si score_local > score_visitante + 0.15 → recomendar "1"
- Si score_visitante > score_local + 0.15 → recomendar "2"
- Si diferencia < 0.15 → recomendar "X"
- Confidence = diferencia normalizada entre 0.50 y 0.85

**Score Ambos Anotan:**
- Si avg_goles_recibidos_local > 0.8 Y avg_goles_recibidos_visitante > 0.8 → "Sí"
- Confidence basada en el promedio de goles recibidos combinado

**Score Over/Under 2.5:**
- Promedio de goles por partido en los últimos 10 encuentros de ambos equipos
- Si promedio_combinado > 2.5 → "Over"
- Confidence basada en qué tan lejos está del umbral

### Stub de IA (ai_service.py)

Este archivo debe existir pero puede estar vacío de lógica real. Estructura obligatoria:

```python
class AIService:
    def __init__(self):
        self.enabled = False  # Se activa cuando se configure Claude

    async def enhance_analysis(self, stats_data: dict) -> dict:
        """
        Cuando enabled=False, retorna los stats sin modificar.
        Cuando enabled=True, llamará a Claude Sonnet con los datos
        y enriquecerá las recomendaciones. (A implementar después)
        """
        if not self.enabled:
            return stats_data
        # TODO: Integración con Claude Sonnet
        return stats_data
```

### Caché de datos

Para no exceder los límites de la API gratuita (10 req/min, 100/día):
- Cachear respuestas de football-data.org en SQLite por 6 horas
- Tabla `api_cache` con columnas: `key` (TEXT PRIMARY KEY), `data` (JSON TEXT), `expires_at` (DATETIME)
- Antes de cada llamada a la API, verificar si hay caché válida

### Manejo de errores

Todos los endpoints deben retornar errores en formato consistente:

```json
{
  "error": true,
  "code": "FOOTBALL_API_ERROR" | "MATCH_NOT_FOUND" | "INSUFFICIENT_DATA" | "INTERNAL_ERROR",
  "message": "Descripción en español legible para el usuario",
  "detail": "Detalle técnico opcional"
}
```

Códigos HTTP: 404 para no encontrado, 503 para error de API externa, 500 para errores internos.
Nunca exponer stack traces al frontend.

---

## Frontend: reglas que no se rompen

### Diseño visual

- Fondo oscuro (dark mode): `bg-gray-900` como base
- Colores de acento: verde esmeralda para confianza alta (`emerald-400`), amarillo para media (`yellow-400`), rojo para baja (`red-400`)
- Tipografía: Inter o system-ui
- La interfaz está completamente en **español**
- Cards con `bg-gray-800` y bordes `border-gray-700`
- Todo el texto debe ser legible: mínimo `text-gray-300` sobre fondos oscuros

### Flujo de pantallas

```
[Pantalla inicial]
  → Logo + título "Análisis Mundial 2026"
  → MatchSelector: lista de partidos agrupados por fase (Grupos, Octavos, etc.)
  → Al seleccionar un partido → mostrar MatchCard

[MatchCard seleccionado]
  → Bandera + nombre de ambas selecciones
  → Fecha y hora del partido
  → Botón "Analizar partido" prominente

[Resultado del análisis]
  → StatsPanel: comparativa lado a lado de ambos equipos
      - Forma últimos 5 partidos (iconos W/D/L)
      - Promedio goles anotados/recibidos
      - Estadísticas H2H
  → BettingRecommendation: las 3 recomendaciones
      - Resultado (1/X/2) con ConfidenceBar
      - Ambos anotan (Sí/No) con ConfidenceBar
      - Más/Menos 2.5 goles con ConfidenceBar
      - Destacado: "Mejor apuesta" con resumen
```

### Estado de la app (useAnalysis hook)

```javascript
{
  matches: [],           // Lista de partidos
  selectedMatch: null,   // Partido seleccionado
  analysis: null,        // Resultado del análisis
  loading: false,        // Estado de carga
  error: null            // Error si lo hay
}
```

### Llamadas al backend (api.js)

```javascript
const API_BASE = 'http://localhost:8000/api'

export const fetchMatches = () => fetch(`${API_BASE}/matches`).then(r => r.json())
export const fetchAnalysis = (matchId) => fetch(`${API_BASE}/analysis/${matchId}`).then(r => r.json())
```

No usar librerías externas de HTTP. Solo fetch nativo.

### Componente ConfidenceBar

Barra de progreso visual que muestra el nivel de confianza:
- 0-50%: roja
- 51-70%: amarilla
- 71-100%: verde
- Mostrar el porcentaje como número junto a la barra
- Siempre mostrar el texto de razonamiento debajo

### Estados de carga y error

- Loading: spinner centrado con texto "Analizando partido..."
- Error de red: mensaje "No se pudo conectar con el servidor. Verifica que el backend esté corriendo."
- Error de datos insuficientes: "No hay suficientes datos para analizar este partido."
- Nunca mostrar errores técnicos crudos al usuario

---

## Base de datos

### Tablas obligatorias

```sql
-- Partidos del Mundial
CREATE TABLE matches (
    id TEXT PRIMARY KEY,           -- ID de football-data.org
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    home_team_code TEXT,           -- Código de 3 letras (ESP, BRA, etc.)
    away_team_code TEXT,
    match_date DATETIME,
    group_name TEXT,               -- "Grupo A", "Octavos", etc.
    stage TEXT,                    -- "GROUP_STAGE", "ROUND_OF_16", etc.
    status TEXT,                   -- "SCHEDULED", "LIVE", "FINISHED"
    home_score INTEGER,
    away_score INTEGER,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Caché de respuestas de la API
CREATE TABLE api_cache (
    key TEXT PRIMARY KEY,
    data TEXT NOT NULL,            -- JSON serializado
    expires_at DATETIME NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Análisis guardados
CREATE TABLE analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id TEXT NOT NULL,
    analysis_data TEXT NOT NULL,   -- JSON completo del análisis
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (match_id) REFERENCES matches(id)
);
```

---

## Script de arranque (start.sh)

```bash
#!/bin/bash
set -e

echo "🌍 Iniciando Sistema de Análisis Mundial 2026..."

# Verificar que existe .env
if [ ! -f backend/.env ]; then
    echo "❌ Error: No existe backend/.env"
    echo "   Copia backend/.env.example a backend/.env y configura tu API key"
    exit 1
fi

# Backend
echo "🔧 Instalando dependencias del backend..."
cd backend
pip install -r requirements.txt -q
echo "🚀 Iniciando backend en puerto 8000..."
uvicorn main:app --reload --port 8000 &
BACKEND_PID=$!
cd ..

# Frontend
echo "📦 Instalando dependencias del frontend..."
cd frontend
npm install --silent
echo "🎨 Iniciando frontend en puerto 5173..."
npm run dev &
FRONTEND_PID=$!
cd ..

echo ""
echo "✅ Sistema listo!"
echo "   Frontend: http://localhost:5173"
echo "   Backend:  http://localhost:8000"
echo "   API Docs: http://localhost:8000/docs"
echo ""
echo "Presiona Ctrl+C para detener todo"

# Esperar y limpiar al salir
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo 'Sistema detenido.'" EXIT
wait
```

---

## README.md (contenido obligatorio)

El README debe incluir:
1. Descripción del proyecto en 2-3 líneas
2. **Requisitos previos**: Python 3.11+, Node.js 18+, cuenta en football-data.org
3. **Instalación paso a paso**: clonar, copiar .env, pegar API key, ejecutar start.sh
4. **Dónde obtener la API key**: enlace directo a https://www.football-data.org/client/register
5. **Descripción de los endpoints** disponibles
6. **Cómo funciona el análisis**: explicación breve del algoritmo de recomendación
7. **Próximos pasos**: sección "Integración con IA" indicando que ai_service.py está listo para conectar Claude Sonnet

---

## Datos del Mundial 2026

El torneo usa el ID de competición `WC` en football-data.org.
La temporada es `2026`.

Endpoint base para partidos: `https://api.football-data.org/v4/competitions/WC/matches`

Filtros útiles:
- `?season=2026` → todos los partidos
- `?stage=GROUP_STAGE` → solo fase de grupos
- `?status=SCHEDULED` → partidos por jugar

Headers obligatorios en cada request:
```
X-Auth-Token: {FOOTBALL_DATA_API_KEY}
```

---

## Principios de desarrollo

1. **Funcional primero**: el sistema debe funcionar sin IA. La IA es una mejora, no un requisito.
2. **Simple beats clever**: si hay dos formas de hacerlo, elegir la más simple.
3. **Errores claros**: todo error que llega al usuario debe estar en español y ser accionable.
4. **Sin over-engineering**: no usar patrones complejos innecesarios. Una función, una responsabilidad.
5. **Caché agresivo**: la API gratuita tiene límites. Cachear todo lo que se pueda en SQLite.
6. **Un solo comando**: `./start.sh` debe ser suficiente para levantar todo desde cero.

---

## Lo que NO construir en esta fase

- Autenticación / login de usuarios
- Sistema de registro de apuestas o historial personal
- Notificaciones en tiempo real (WebSockets)
- Soporte para otros torneos fuera del Mundial 2026
- Integración directa con casas de apuestas
- La lógica real de Claude Sonnet en ai_service.py (solo el stub)

Estos son candidatos para fases posteriores. No los implementes aunque parezcan fáciles de agregar.
