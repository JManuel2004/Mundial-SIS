import FormStrip from './FormStrip'
import StatComparison from './StatComparison'

function StatRow({ label, home, away, highlight = false }) {
  return (
    <div className={`flex justify-between items-center py-1.5 ${highlight ? 'text-white' : 'text-gray-300'}`}>
      <span className={`text-sm tabular-nums font-${highlight ? 'bold' : 'medium'}`}>{home}</span>
      <span className="text-gray-600 text-xs text-center flex-1 px-2">{label}</span>
      <span className={`text-sm tabular-nums font-${highlight ? 'bold' : 'medium'}`}>{away}</span>
    </div>
  )
}

function TeamHeader({ stats, side }) {
  const align = side === 'home' ? 'items-start' : 'items-end'
  return (
    <div className={`flex flex-col ${align} gap-2`}>
      <span className="text-white font-bold text-sm">{stats.team_name}</span>
      <FormStrip results={stats.last_5_results} reverse={side === 'away'} />
      {stats.group_context && (
        <span className={`text-xs px-2 py-0.5 rounded-full border ${
          stats.group_context.includes('Clasificado') || stats.group_context.includes('Líder')
            ? 'text-emerald-400 border-emerald-900 bg-emerald-950'
            : stats.group_context.includes('Eliminado')
            ? 'text-red-400 border-red-900 bg-red-950'
            : 'text-yellow-400 border-yellow-900 bg-yellow-950'
        }`}>
          {stats.group_context}
        </span>
      )}
    </div>
  )
}

export default function StatsPanel({ homeStats, awayStats, h2h }) {
  return (
    <div className="space-y-4 animate-fade-in">
      {/* Form & context */}
      <div className="bg-navy-800 border border-gray-800 rounded-xl p-5">
        <h3 className="text-gray-400 text-xs uppercase tracking-wider font-medium mb-4">Forma reciente</h3>
        <div className="grid grid-cols-2 gap-4">
          <TeamHeader stats={homeStats} side="home" />
          <TeamHeader stats={awayStats} side="away" />
        </div>

        <div className="mt-4 pt-4 border-t border-gray-800 grid grid-cols-2 gap-2 text-xs text-gray-500">
          <div>
            <span className="text-white font-medium">{homeStats.form_points}/15 pts</span> · {homeStats.win_streak > 0 ? `${homeStats.win_streak} victorias seguidas` : `${homeStats.unbeaten_streak} sin perder`}
          </div>
          <div className="text-right">
            {awayStats.win_streak > 0 ? `${awayStats.win_streak} victorias seguidas` : `${awayStats.unbeaten_streak} sin perder`} · <span className="text-white font-medium">{awayStats.form_points}/15 pts</span>
          </div>
        </div>
      </div>

      {/* Stats comparison */}
      <div className="bg-navy-800 border border-gray-800 rounded-xl p-5">
        <h3 className="text-gray-400 text-xs uppercase tracking-wider font-medium mb-1">
          Estadísticas comparadas
          <span className="ml-2 text-blue-500 normal-case">{homeStats.team_name}</span>
          <span className="text-gray-700 mx-1">/</span>
          <span className="text-emerald-500 normal-case">{awayStats.team_name}</span>
        </h3>

        <StatComparison
          label="Goles anotados / partido"
          homeValue={homeStats.avg_goals_scored}
          awayValue={awayStats.avg_goals_scored}
          tooltip="Promedio de últimos 10 partidos"
        />
        <StatComparison
          label="Goles recibidos / partido"
          homeValue={homeStats.avg_goals_conceded}
          awayValue={awayStats.avg_goals_conceded}
          tooltip="Promedio de últimos 10 partidos"
        />
        <StatComparison
          label="Tasa de victorias %"
          homeValue={Math.round(homeStats.win_rate * 100)}
          awayValue={Math.round(awayStats.win_rate * 100)}
          unit="%"
        />
        <StatComparison
          label="Porterías a cero"
          homeValue={homeStats.clean_sheets}
          awayValue={awayStats.clean_sheets}
          tooltip="De los últimos 5 partidos"
        />
        {homeStats.avg_goals_first_half !== null && awayStats.avg_goals_first_half !== null && (
          <StatComparison
            label="Goles en 1ª mitad / partido"
            homeValue={homeStats.avg_goals_first_half}
            awayValue={awayStats.avg_goals_first_half}
          />
        )}
        {homeStats.avg_goals_second_half !== null && awayStats.avg_goals_second_half !== null && (
          <StatComparison
            label="Goles en 2ª mitad / partido"
            homeValue={homeStats.avg_goals_second_half}
            awayValue={awayStats.avg_goals_second_half}
          />
        )}
        {homeStats.first_goal_pct !== null && awayStats.first_goal_pct !== null && (
          <StatComparison
            label="Marcó en 1ª mitad %"
            homeValue={Math.round(homeStats.first_goal_pct * 100)}
            awayValue={Math.round(awayStats.first_goal_pct * 100)}
            unit="%"
            tooltip="% de partidos donde marcó en la primera mitad"
          />
        )}
      </div>

      {/* H2H */}
      <div className="bg-navy-800 border border-gray-800 rounded-xl p-5">
        <h3 className="text-gray-400 text-xs uppercase tracking-wider font-medium mb-4">
          Historial de enfrentamientos · {h2h.total_matches} partidos
        </h3>
        {h2h.total_matches === 0 ? (
          <p className="text-gray-600 text-sm text-center py-2">No hay datos de enfrentamientos disponibles</p>
        ) : (
          <>
            <div className="grid grid-cols-3 gap-3 text-center mb-4">
              <div className="bg-navy-700 rounded-lg py-3">
                <p className="text-2xl font-bold text-blue-400">{h2h.home_wins}</p>
                <p className="text-gray-500 text-xs mt-0.5 truncate px-1">{homeStats.team_name.split(' ')[0]}</p>
              </div>
              <div className="bg-navy-700 rounded-lg py-3">
                <p className="text-2xl font-bold text-gray-400">{h2h.draws}</p>
                <p className="text-gray-500 text-xs mt-0.5">Empates</p>
              </div>
              <div className="bg-navy-700 rounded-lg py-3">
                <p className="text-2xl font-bold text-emerald-400">{h2h.away_wins}</p>
                <p className="text-gray-500 text-xs mt-0.5 truncate px-1">{awayStats.team_name.split(' ')[0]}</p>
              </div>
            </div>
            <p className="text-gray-500 text-xs text-center mb-2">
              {h2h.avg_goals_per_match} goles promedio por partido
            </p>
            {h2h.last_3_results.length > 0 && (
              <div className="space-y-1">
                {h2h.last_3_results.map((r, i) => (
                  <p key={i} className="text-gray-600 text-xs text-center font-mono">{r}</p>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
