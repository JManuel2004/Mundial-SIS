import { useState } from 'react'

const FLAG_EMOJI = {
  MEX:'🇲🇽',RSA:'🇿🇦',KOR:'🇰🇷',CZE:'🇨🇿',CAN:'🇨🇦',BIH:'🇧🇦',QAT:'🇶🇦',SUI:'🇨🇭',
  USA:'🇺🇸',AUS:'🇦🇺',PAR:'🇵🇾',TUR:'🇹🇷',BRA:'🇧🇷',MAR:'🇲🇦',HAI:'🇭🇹',SCO:'🏴󠁧󠁢󠁳󠁣󠁴󠁿',
  GER:'🇩🇪',CUR:'🇨🇼',NED:'🇳🇱',JPN:'🇯🇵',CIV:'🇨🇮',ECU:'🇪🇨',SWE:'🇸🇪',TUN:'🇹🇳',
  ESP:'🇪🇸',KSA:'🇸🇦',BEL:'🇧🇪',EGY:'🇪🇬',URY:'🇺🇾',IRN:'🇮🇷',NZL:'🇳🇿',CPV:'🇨🇻',
  FRA:'🇫🇷',SEN:'🇸🇳',IRQ:'🇮🇶',NOR:'🇳🇴',ARG:'🇦🇷',ALG:'🇩🇿',AUT:'🇦🇹',JOR:'🇯🇴',
  POR:'🇵🇹',COD:'🇨🇩',ENG:'🏴󠁧󠁢󠁥󠁮󠁧󠁿',CRO:'🇭🇷',GHA:'🇬🇭',PAN:'🇵🇦',UZB:'🇺🇿',COL:'🇨🇴',
}

const STAGES = [
  { key: 'GROUP_STAGE', label: 'Grupos' },
  { key: 'LAST_32', label: 'Ronda 32' },
  { key: 'LAST_16', label: 'Octavos' },
  { key: 'QUARTER_FINALS', label: 'Cuartos' },
  { key: 'SEMI_FINALS', label: 'Semis' },
  { key: 'THIRD_PLACE', label: '3er puesto' },
  { key: 'FINAL', label: 'Final' },
]

function formatTime(dateStr) {
  if (!dateStr) return '—'
  const d = new Date(dateStr)
  return d.toLocaleDateString('es-ES', { day: '2-digit', month: 'short' }) +
    ' · ' + d.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' })
}

function flag(code) {
  return FLAG_EMOJI[code] || '🏳️'
}

export default function MatchSelector({ matches, selectedMatch, onSelect }) {
  const availableStages = STAGES.filter(s => matches.some(m => m.stage === s.key))
  const [activeStage, setActiveStage] = useState(availableStages[0]?.key || 'GROUP_STAGE')

  const filtered = matches.filter(m => m.stage === activeStage)

  return (
    <div className="flex flex-col h-full">
      {/* Stage tabs */}
      <div className="border-b border-gray-800 px-2 pt-3">
        <div className="flex gap-1 overflow-x-auto pb-0 scrollbar-hide">
          {availableStages.map(s => (
            <button
              key={s.key}
              onClick={() => setActiveStage(s.key)}
              className={`shrink-0 px-3 py-2 text-xs font-medium rounded-t transition-colors whitespace-nowrap border-b-2 ${
                activeStage === s.key
                  ? 'text-blue-400 border-blue-400 bg-blue-950/30'
                  : 'text-gray-500 border-transparent hover:text-gray-300'
              }`}
            >
              {s.label}
            </button>
          ))}
        </div>
      </div>

      {/* Match list */}
      <div className="flex-1 overflow-y-auto py-2">
        {filtered.length === 0 ? (
          <p className="text-gray-600 text-xs text-center py-8">No hay partidos en esta fase</p>
        ) : (
          filtered.map(m => (
            <button
              key={m.id}
              onClick={() => onSelect(m)}
              className={`w-full text-left px-3 py-2.5 transition-all duration-150 border-l-2 ${
                selectedMatch?.id === m.id
                  ? 'bg-blue-950/40 border-blue-500'
                  : 'border-transparent hover:bg-navy-700 hover:border-gray-600'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 min-w-0">
                  <span className="text-base leading-none">{flag(m.home_team_code)}</span>
                  <span className={`text-sm font-medium truncate ${selectedMatch?.id === m.id ? 'text-white' : 'text-gray-300'}`}>
                    {m.home_team || 'Por definir'}
                  </span>
                </div>
                <span className="text-gray-600 text-xs shrink-0">vs</span>
                <div className="flex items-center gap-1.5 min-w-0 flex-row-reverse">
                  <span className="text-base leading-none">{flag(m.away_team_code)}</span>
                  <span className={`text-sm font-medium truncate text-right ${selectedMatch?.id === m.id ? 'text-white' : 'text-gray-300'}`}>
                    {m.away_team || 'Por definir'}
                  </span>
                </div>
              </div>
              <div className="flex items-center justify-between mt-1">
                <span className="text-gray-600 text-xs">{m.group_name?.replace('GROUP_', 'Grupo ') || ''}</span>
                <span className="text-gray-600 text-xs">{formatTime(m.match_date)}</span>
              </div>
            </button>
          ))
        )}
      </div>
    </div>
  )
}
