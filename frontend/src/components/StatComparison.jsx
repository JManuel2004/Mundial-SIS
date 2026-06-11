export default function StatComparison({ label, homeValue, awayValue, unit = '', tooltip = '' }) {
  const total = (Number(homeValue) + Number(awayValue)) || 1
  const homePct = (Number(homeValue) / total) * 100
  const awayPct = (Number(awayValue) / total) * 100

  const homeColor = Number(homeValue) >= Number(awayValue) ? 'bg-blue-500' : 'bg-blue-800'
  const awayColor = Number(awayValue) >= Number(homeValue) ? 'bg-emerald-500' : 'bg-emerald-800'

  return (
    <div className="py-2.5 border-b border-gray-800 last:border-0 group">
      <div className="flex justify-between items-center mb-1.5">
        <span className="text-white font-semibold text-sm tabular-nums">
          {homeValue}{unit}
        </span>
        <span className="text-gray-500 text-xs text-center px-2 flex-1 group relative">
          {label}
          {tooltip && (
            <span className="hidden group-hover:block absolute bottom-full left-1/2 -translate-x-1/2 bg-navy-700 border border-gray-600 text-gray-300 text-xs rounded px-2 py-1 whitespace-nowrap z-10 mb-1">
              {tooltip}
            </span>
          )}
        </span>
        <span className="text-white font-semibold text-sm tabular-nums">
          {awayValue}{unit}
        </span>
      </div>
      <div className="flex h-1.5 rounded-full overflow-hidden gap-px">
        <div
          className={`${homeColor} transition-all duration-700 rounded-l-full`}
          style={{ width: `${homePct}%` }}
        />
        <div
          className={`${awayColor} transition-all duration-700 rounded-r-full`}
          style={{ width: `${awayPct}%` }}
        />
      </div>
    </div>
  )
}
