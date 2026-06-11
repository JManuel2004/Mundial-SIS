export default function ConfidenceBar({ confidence, reasoning, showReasoning = true }) {
  const pct = Math.round(confidence * 100)
  const color = pct > 70 ? 'bg-emerald-500' : pct > 55 ? 'bg-yellow-500' : 'bg-red-500'
  const textColor = pct > 70 ? 'text-emerald-400' : pct > 55 ? 'text-yellow-400' : 'text-red-400'

  return (
    <div>
      <div className="flex items-center gap-2 mb-1">
        <div className="flex-1 bg-navy-700 rounded-full h-1.5 overflow-hidden">
          <div
            className={`${color} h-full rounded-full transition-all duration-700`}
            style={{ width: `${pct}%` }}
          />
        </div>
        <span className={`${textColor} font-bold text-sm tabular-nums w-9 text-right`}>{pct}%</span>
      </div>
      {showReasoning && reasoning && (
        <p className="text-gray-500 text-xs leading-relaxed">{reasoning}</p>
      )}
    </div>
  )
}
