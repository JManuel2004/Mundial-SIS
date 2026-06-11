const STYLES = {
  W: { bg: 'bg-emerald-500', text: 'text-white', label: 'G' },
  D: { bg: 'bg-gray-600', text: 'text-gray-200', label: 'E' },
  L: { bg: 'bg-red-500', text: 'text-white', label: 'P' },
}

export default function FormStrip({ results, reverse = false }) {
  const items = results.map((r, i) => {
    const s = STYLES[r] || STYLES.D
    return (
      <div
        key={i}
        className={`w-7 h-7 rounded-full ${s.bg} ${s.text} flex items-center justify-center text-xs font-bold shrink-0`}
        title={r === 'W' ? 'Victoria' : r === 'D' ? 'Empate' : 'Derrota'}
      >
        {s.label}
      </div>
    )
  })

  return (
    <div className={`flex gap-1.5 ${reverse ? 'flex-row-reverse' : 'flex-row'}`}>
      {items}
    </div>
  )
}
