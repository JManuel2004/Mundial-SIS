const FLAG_EMOJI = {
  MEX:'🇲🇽',RSA:'🇿🇦',KOR:'🇰🇷',CZE:'🇨🇿',CAN:'🇨🇦',BIH:'🇧🇦',QAT:'🇶🇦',SUI:'🇨🇭',
  USA:'🇺🇸',AUS:'🇦🇺',PAR:'🇵🇾',TUR:'🇹🇷',BRA:'🇧🇷',MAR:'🇲🇦',HAI:'🇭🇹',SCO:'🏴󠁧󠁢󠁳󠁣󠁴󠁿',
  GER:'🇩🇪',CUR:'🇨🇼',NED:'🇳🇱',JPN:'🇯🇵',CIV:'🇨🇮',ECU:'🇪🇨',SWE:'🇸🇪',TUN:'🇹🇳',
  ESP:'🇪🇸',KSA:'🇸🇦',BEL:'🇧🇪',EGY:'🇪🇬',URY:'🇺🇾',IRN:'🇮🇷',NZL:'🇳🇿',CPV:'🇨🇻',
  FRA:'🇫🇷',SEN:'🇸🇳',IRQ:'🇮🇶',NOR:'🇳🇴',ARG:'🇦🇷',ALG:'🇩🇿',AUT:'🇦🇹',JOR:'🇯🇴',
  POR:'🇵🇹',COD:'🇨🇩',ENG:'🏴󠁧󠁢󠁥󠁮󠁧󠁿',CRO:'🇭🇷',GHA:'🇬🇭',PAN:'🇵🇦',UZB:'🇺🇿',COL:'🇨🇴',
}

const STAGE_LABELS = {
  GROUP_STAGE:'Fase de Grupos',LAST_32:'Ronda de 32',LAST_16:'Octavos de Final',
  QUARTER_FINALS:'Cuartos de Final',SEMI_FINALS:'Semifinales',THIRD_PLACE:'Tercer Puesto',FINAL:'Final',
}

function formatDate(dateStr) {
  if (!dateStr) return 'Fecha por confirmar'
  const d = new Date(dateStr)
  return d.toLocaleDateString('es-ES', { weekday:'long', day:'2-digit', month:'long', year:'numeric' }) +
    ' · ' + d.toLocaleTimeString('es-ES', { hour:'2-digit', minute:'2-digit' })
}

export default function MatchCard({ match, onAnalyze, loading, analysisReady }) {
  return (
    <div className="bg-navy-800 border border-gray-800 rounded-xl p-6 animate-fade-in">
      <div className="text-center mb-1">
        <span className="text-xs text-gray-600 uppercase tracking-widest">
          {STAGE_LABELS[match.stage] || match.stage}
          {match.group_name && ` · ${match.group_name.replace('GROUP_', 'Grupo ')}`}
        </span>
      </div>

      <div className="flex items-center justify-between my-5 px-4">
        <div className="flex flex-col items-center gap-2 flex-1">
          <span className="text-5xl">{FLAG_EMOJI[match.home_team_code] || '🏳️'}</span>
          <span className="text-white font-bold text-base text-center leading-tight">{match.home_team || 'Por definir'}</span>
          <span className="text-gray-500 text-xs">{match.home_team_code}</span>
        </div>

        <div className="flex flex-col items-center gap-1 px-4">
          <span className="text-gray-600 font-bold text-xl">VS</span>
          {(match.home_score !== null && match.away_score !== null) && (
            <span className="text-white font-mono text-2xl font-bold">
              {match.home_score} — {match.away_score}
            </span>
          )}
        </div>

        <div className="flex flex-col items-center gap-2 flex-1">
          <span className="text-5xl">{FLAG_EMOJI[match.away_team_code] || '🏳️'}</span>
          <span className="text-white font-bold text-base text-center leading-tight">{match.away_team || 'Por definir'}</span>
          <span className="text-gray-500 text-xs">{match.away_team_code}</span>
        </div>
      </div>

      <p className="text-gray-500 text-xs text-center mb-5 capitalize">{formatDate(match.match_date)}</p>

      {!analysisReady ? (
        <button
          onClick={onAnalyze}
          disabled={loading}
          className="w-full py-3 bg-blue-600 hover:bg-blue-500 disabled:bg-blue-900 disabled:cursor-not-allowed text-white font-semibold rounded-lg transition-all duration-200 text-base shadow-lg shadow-blue-900/20"
        >
          {loading ? 'Analizando...' : 'Analizar partido'}
        </button>
      ) : (
        <button
          onClick={onAnalyze}
          disabled={loading}
          className="w-full py-2.5 bg-navy-700 hover:bg-navy-600 border border-gray-700 text-gray-400 hover:text-gray-300 font-medium rounded-lg transition-all duration-200 text-sm"
        >
          Actualizar análisis
        </button>
      )}
    </div>
  )
}
