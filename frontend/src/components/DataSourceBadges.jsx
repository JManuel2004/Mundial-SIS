/**
 * DataSourceBadges — muestra de qué fuentes provienen los datos del análisis.
 *
 * Solo se renderizan las fuentes que efectivamente respondieron.
 * Si los datos son limitados (solo ranking FIFA), muestra un banner sutil.
 */

const SOURCE_META = {
  'api-football': {
    label: '⚽ API-Football',
    tooltip: 'Historial real de partidos, marcadores por tiempo y H2H',
    cls: 'bg-cyan-950 text-cyan-300 border-cyan-800',
  },
  sofascore: {
    label: '📊 Sofascore',
    tooltip: 'Partidos recientes y enfrentamientos directos (H2H)',
    cls: 'bg-blue-950 text-blue-300 border-blue-800',
  },
  fifa: {
    label: '🏆 FIFA Ranking',
    tooltip: 'Posición y puntos del ranking FIFA oficial',
    cls: 'bg-emerald-950 text-emerald-300 border-emerald-800',
  },
  fbref: {
    label: '📈 FBref',
    tooltip: 'Estadísticas avanzadas (xG, posesión)',
    cls: 'bg-purple-950 text-purple-300 border-purple-800',
  },
  transfermarkt: {
    label: '💰 Transfermarkt',
    tooltip: 'Valor de mercado del plantel',
    cls: 'bg-amber-950 text-amber-300 border-amber-800',
  },
}

export default function DataSourceBadges({ sources = [], lowData = false, dataQuality }) {
  const known = sources.filter((s) => SOURCE_META[s])

  return (
    <div className="space-y-2">
      {known.length > 0 && (
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-gray-600 text-xs">Fuentes:</span>
          {known.map((s) => {
            const meta = SOURCE_META[s]
            return (
              <span
                key={s}
                title={meta.tooltip}
                className={`text-xs px-2 py-0.5 rounded-full border font-medium cursor-help ${meta.cls}`}
              >
                {meta.label}
              </span>
            )
          })}
          {typeof dataQuality === 'number' && (
            <span className="text-gray-600 text-xs ml-auto">
              Calidad de datos: {Math.round(dataQuality * 100)}%
            </span>
          )}
        </div>
      )}

      {lowData && (
        <div className="bg-navy-800 border border-yellow-900/60 rounded-lg px-3 py-2 flex items-center gap-2">
          <span className="text-yellow-500 text-xs">ℹ</span>
          <p className="text-yellow-300/80 text-xs">
            Datos en vivo limitados — usando ranking FIFA como base. Las probabilidades
            son orientativas y su confianza es menor.
          </p>
        </div>
      )}
    </div>
  )
}
