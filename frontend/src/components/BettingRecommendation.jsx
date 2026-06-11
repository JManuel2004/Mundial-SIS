/**
 * BettingRecommendation — visualización de las recomendaciones del motor estadístico.
 *
 * Muestra: probabilidades 1X2 / Over-Under / BTS, narrativa, factores clave,
 * marcador más probable, confianza del análisis y el badge del motor.
 */

import ScoreMatrix from './ScoreMatrix'
import ModelInfo from './ModelInfo'
import DataSourceBadges from './DataSourceBadges'

const RISK_STYLES = {
  BAJO:  { badge: 'bg-emerald-950 text-emerald-400 border-emerald-800', label: 'Riesgo BAJO' },
  MEDIO: { badge: 'bg-yellow-950  text-yellow-400  border-yellow-800',  label: 'Riesgo MEDIO' },
  ALTO:  { badge: 'bg-red-950     text-red-400     border-red-800',     label: 'Riesgo ALTO' },
}

function ProbCard({ label, probability, highlight }) {
  const pct = Math.round((probability || 0) * 100)
  const barColor = pct > 55 ? 'bg-blue-500' : 'bg-gray-600'
  return (
    <div className={`bg-navy-900 border rounded-xl p-4 flex flex-col gap-2 ${highlight ? 'border-blue-600' : 'border-gray-800'}`}>
      <span className="text-gray-400 text-xs uppercase tracking-wider">{label}</span>
      <span className={`text-3xl font-black tabular-nums ${pct > 55 ? 'text-white' : 'text-gray-400'}`}>
        {pct}%
      </span>
      <div className="w-full bg-gray-800 rounded-full h-1.5">
        <div className={`${barColor} h-1.5 rounded-full transition-all`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

export default function BettingRecommendation({ recommendation, homeTeam, awayTeam }) {
  const {
    probabilities = {},
    analysis_narrative,
    key_factors = [],
    risk_level,
    value_bet,
    best_bet,
    best_bet_prob,
    analysis_confidence,
    confidence_percentage,
    confidence_warnings = [],
    top_scores = [],
    data_sources = [],
    data_quality,
    low_data = false,
    model_version,
    home_form_index,
    away_form_index,
    home_form_matches,
    away_form_matches,
    home_need_label,
    away_need_label,
    expected_goals,
  } = recommendation

  const risk = RISK_STYLES[risk_level] || RISK_STYLES.MEDIO
  const hw = probabilities.home_win || 0
  const dr = probabilities.draw || 0
  const aw = probabilities.away_win || 0
  const over = probabilities.over_25 || 0
  const bts = probabilities.bts || 0

  const maxProb = Math.max(hw, dr, aw)

  return (
    <div className="space-y-4 animate-fade-in">

      {/* ── Header ── */}
      <div className="flex items-center justify-between flex-wrap gap-2">
        <h2 className="text-white font-bold text-lg">Análisis estadístico</h2>
        <div className="flex items-center gap-2 flex-wrap">
          <span className={`text-xs px-2.5 py-1 rounded-full border font-medium ${risk.badge}`}>
            {risk.label}
          </span>
          <span className="text-xs px-2.5 py-1 rounded-full border font-medium bg-blue-950 text-blue-400 border-blue-800">
            ⚙ Motor Estadístico v1.0
          </span>
        </div>
      </div>

      {/* ── Procedencia de los datos ── */}
      <DataSourceBadges sources={data_sources} lowData={low_data} dataQuality={data_quality} />

      {/* ── Advertencias de confianza ── */}
      {confidence_warnings.length > 0 && (
        <div className="bg-yellow-950 border border-yellow-800 rounded-lg px-4 py-3 space-y-1">
          {confidence_warnings.map((w, i) => (
            <div key={i} className="flex items-start gap-2">
              <svg viewBox="0 0 24 24" className="w-4 h-4 text-yellow-400 fill-current mt-0.5 shrink-0">
                <path d="M12 2L1 21h22L12 2zm0 3.5L20.5 19h-17L12 5.5zM11 10v4h2v-4h-2zm0 6v2h2v-2h-2z"/>
              </svg>
              <p className="text-yellow-300 text-xs leading-relaxed">{w}</p>
            </div>
          ))}
        </div>
      )}

      {/* ── Confianza del análisis ── */}
      {analysis_confidence != null && (
        <div className="bg-navy-800 border border-gray-800 rounded-xl px-4 py-3 flex items-center justify-between gap-4">
          <div>
            <p className="text-gray-500 text-xs">Confianza del análisis</p>
            <p className="text-gray-300 text-xs mt-0.5">
              Basado en {home_form_matches || 0} partidos de {homeTeam} y {away_form_matches || 0} de {awayTeam}
            </p>
          </div>
          <div className="text-right">
            <span className={`text-2xl font-black tabular-nums ${
              (confidence_percentage || 0) >= 75 ? 'text-emerald-400' :
              (confidence_percentage || 0) >= 60 ? 'text-yellow-400' : 'text-red-400'
            }`}>
              {Math.round(confidence_percentage || 0)}%
            </span>
          </div>
        </div>
      )}

      {/* ── Probabilidades 1X2 ── */}
      <div className="grid grid-cols-3 gap-3">
        <ProbCard label={`Victoria ${homeTeam}`} probability={hw} highlight={hw === maxProb && maxProb > 0.4} />
        <ProbCard label="Empate"                 probability={dr} highlight={dr === maxProb && maxProb > 0.4} />
        <ProbCard label={`Victoria ${awayTeam}`} probability={aw} highlight={aw === maxProb && maxProb > 0.4} />
      </div>

      {/* ── Mercados secundarios ── */}
      <div className="grid grid-cols-2 gap-3">
        <div className="bg-navy-800 border border-gray-800 rounded-xl p-4">
          <p className="text-gray-400 text-xs uppercase tracking-wider mb-2">Over / Under 2.5</p>
          <div className="flex items-end gap-2">
            <span className="text-white font-bold text-lg">Over: {Math.round(over * 100)}%</span>
            <span className="text-gray-500 text-sm pb-0.5">Under: {Math.round((1 - over) * 100)}%</span>
          </div>
          {value_bet && value_bet.toLowerCase().includes('over') && (
            <span className="mt-2 inline-block bg-yellow-500 text-black text-xs font-bold px-2 py-0.5 rounded-full">⭐ VALOR</span>
          )}
        </div>
        <div className="bg-navy-800 border border-gray-800 rounded-xl p-4">
          <p className="text-gray-400 text-xs uppercase tracking-wider mb-2">Ambos Anotan (GG)</p>
          <div className="flex items-end gap-2">
            <span className="text-white font-bold text-lg">GG: {Math.round(bts * 100)}%</span>
            <span className="text-gray-500 text-sm pb-0.5">NG: {Math.round((1 - bts) * 100)}%</span>
          </div>
          {value_bet && value_bet.toLowerCase().includes('ambos') && (
            <span className="mt-2 inline-block bg-yellow-500 text-black text-xs font-bold px-2 py-0.5 rounded-full">⭐ VALOR</span>
          )}
        </div>
      </div>

      {/* ── Goles esperados ── */}
      {expected_goals && (
        <div className="bg-navy-800 border border-gray-800 rounded-xl px-4 py-3 flex items-center gap-6">
          <div>
            <p className="text-gray-500 text-xs">Goles esperados (λ)</p>
          </div>
          <div className="flex items-center gap-4 ml-auto">
            <div className="text-center">
              <p className="text-gray-400 text-xs truncate max-w-[80px]">{homeTeam}</p>
              <p className="text-blue-400 font-bold text-xl tabular-nums">{expected_goals.home?.toFixed(2)}</p>
            </div>
            <span className="text-gray-600 font-bold">vs</span>
            <div className="text-center">
              <p className="text-gray-400 text-xs truncate max-w-[80px]">{awayTeam}</p>
              <p className="text-blue-400 font-bold text-xl tabular-nums">{expected_goals.away?.toFixed(2)}</p>
            </div>
          </div>
        </div>
      )}

      {/* ── Forma de los equipos ── */}
      {(home_form_index != null || away_form_index != null) && (
        <div className="bg-navy-800 border border-gray-800 rounded-xl px-4 py-3">
          <p className="text-gray-500 text-xs uppercase tracking-wider mb-3">Índice de forma ponderada</p>
          <div className="flex gap-4">
            {[
              { team: homeTeam, fi: home_form_index, need: home_need_label },
              { team: awayTeam, fi: away_form_index, need: away_need_label },
            ].map(({ team, fi, need }) => (
              <div key={team} className="flex-1">
                <div className="flex items-center justify-between mb-1">
                  <span className="text-gray-300 text-xs truncate">{team}</span>
                  <span className={`text-sm font-bold tabular-nums ${fi >= 60 ? 'text-emerald-400' : fi <= 40 ? 'text-red-400' : 'text-yellow-400'}`}>
                    {fi?.toFixed(0)}/100
                  </span>
                </div>
                <div className="w-full bg-gray-800 rounded-full h-1.5">
                  <div
                    className={`h-1.5 rounded-full ${fi >= 60 ? 'bg-emerald-500' : fi <= 40 ? 'bg-red-500' : 'bg-yellow-500'}`}
                    style={{ width: `${fi || 0}%` }}
                  />
                </div>
                {need && <p className="text-gray-600 text-xs mt-1">{need}</p>}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ── Mejor apuesta ── */}
      {best_bet && (
        <div className="bg-navy-800 border border-blue-800/50 rounded-xl p-4 flex items-center justify-between gap-4">
          <div>
            <p className="text-gray-400 text-xs mb-1">Resultado más probable</p>
            <p className="text-white font-bold text-lg">{best_bet}</p>
            {value_bet && <p className="text-yellow-400 text-xs mt-1">⭐ {value_bet}</p>}
          </div>
          <div className="text-right shrink-0">
            <span className={`text-3xl font-black tabular-nums ${
              (best_bet_prob || 0) >= 0.60 ? 'text-emerald-400' :
              (best_bet_prob || 0) >= 0.45 ? 'text-yellow-400' : 'text-red-400'
            }`}>
              {Math.round((best_bet_prob || 0) * 100)}%
            </span>
            <p className="text-gray-600 text-xs">probabilidad</p>
          </div>
        </div>
      )}

      {/* ── Marcadores más probables ── */}
      {top_scores.length > 0 && (
        <ScoreMatrix topScores={top_scores} homeTeam={homeTeam} awayTeam={awayTeam} />
      )}

      {/* ── Análisis narrativo ── */}
      {analysis_narrative && (
        <div className="bg-navy-800 border border-gray-800 border-l-4 border-l-blue-500 rounded-xl p-5">
          <div className="flex items-center gap-2 mb-3">
            <svg viewBox="0 0 24 24" className="w-4 h-4 text-blue-400 fill-current">
              <path d="M12 2a10 10 0 0 1 10 10A10 10 0 0 1 12 22 10 10 0 0 1 2 12 10 10 0 0 1 12 2m0 2a8 8 0 0 0-8 8 8 8 0 0 0 8 8 8 8 0 0 0 8-8 8 8 0 0 0-8-8m0 3a5 5 0 0 1 5 5 5 5 0 0 1-5 5 5 5 0 0 1-5-5 5 5 0 0 1 5-5z"/>
            </svg>
            <span className="text-blue-400 text-xs font-semibold uppercase tracking-wider">Análisis estadístico</span>
          </div>
          <p className="text-gray-300 text-sm leading-relaxed">{analysis_narrative}</p>
        </div>
      )}

      {/* ── Factores clave ── */}
      {key_factors.length > 0 && (
        <div className="bg-navy-800 border border-gray-800 rounded-xl p-5">
          <h3 className="text-gray-400 text-xs uppercase tracking-wider font-medium mb-3">Factores clave</h3>
          <ul className="space-y-2">
            {key_factors.map((factor, i) => (
              <li key={i} className="flex items-start gap-2.5 animate-slide-in" style={{ animationDelay: `${i * 80}ms` }}>
                <svg viewBox="0 0 24 24" className="w-4 h-4 text-blue-400 fill-current mt-0.5 shrink-0">
                  <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 14.5v-9l6 4.5-6 4.5z"/>
                </svg>
                <span className="text-gray-300 text-sm">{factor}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* ── ¿Cómo funciona el modelo? ── */}
      <ModelInfo />
    </div>
  )
}
