/**
 * ScoreMatrix — mapa de calor de los 9 marcadores más probables.
 *
 * Muestra visualmente cuáles son los resultados más esperados
 * según el modelo Dixon-Coles.
 */

function HeatColor({ prob, maxProb }) {
  const intensity = maxProb > 0 ? prob / maxProb : 0
  // Del azul oscuro (baja prob) al azul brillante (alta prob)
  const alpha = Math.round(intensity * 100)
  return (
    <div
      className="relative flex flex-col items-center justify-center rounded-lg p-2 min-h-[56px] transition-all"
      style={{ background: `rgba(59, 130, 246, ${0.08 + intensity * 0.72})` }}
    >
      <span className="text-white font-bold text-base tabular-nums leading-tight">
        {HeatColor.score}
      </span>
    </div>
  )
}

function ScoreCell({ score, probability, maxProb }) {
  const intensity = maxProb > 0 ? probability / maxProb : 0
  const pct = Math.round(probability * 100)

  return (
    <div
      className="flex flex-col items-center justify-center rounded-lg p-2 min-h-[56px]"
      style={{ background: `rgba(59, 130, 246, ${0.06 + intensity * 0.70})` }}
      title={`${score} → ${(probability * 100).toFixed(1)}%`}
    >
      <span className="text-white font-bold text-base tabular-nums">{score}</span>
      <span className="text-blue-200 text-xs tabular-nums">{pct}%</span>
    </div>
  )
}

export default function ScoreMatrix({ topScores, homeTeam, awayTeam }) {
  if (!topScores || topScores.length === 0) return null

  const maxProb = topScores[0]?.probability || 0.01

  return (
    <div className="bg-navy-800 border border-gray-800 rounded-xl p-5">
      <div className="flex items-center gap-2 mb-4">
        <span className="text-blue-400 text-sm">⚙</span>
        <h3 className="text-gray-200 text-sm font-semibold">Marcadores más probables</h3>
        <span className="ml-auto text-gray-600 text-xs">modelo Dixon-Coles</span>
      </div>

      {/* Etiquetas de equipos */}
      <div className="flex items-center text-xs text-gray-500 mb-1 px-1">
        <span className="w-14 text-center truncate">{homeTeam}</span>
        <span className="mx-1">–</span>
        <span className="w-14 text-center truncate">{awayTeam}</span>
      </div>

      {/* Grid 3×3 */}
      <div className="grid grid-cols-3 gap-2">
        {topScores.slice(0, 9).map((entry) => (
          <ScoreCell
            key={entry.score}
            score={entry.score}
            probability={entry.probability}
            maxProb={maxProb}
          />
        ))}
      </div>

      {/* Leyenda */}
      <div className="flex items-center gap-2 mt-3">
        <div className="flex items-center gap-1">
          <div className="w-3 h-3 rounded" style={{ background: 'rgba(59,130,246,0.10)' }} />
          <span className="text-gray-600 text-xs">baja</span>
        </div>
        <div className="flex items-center gap-1">
          <div className="w-3 h-3 rounded" style={{ background: 'rgba(59,130,246,0.76)' }} />
          <span className="text-gray-600 text-xs">alta probabilidad</span>
        </div>
      </div>
    </div>
  )
}
