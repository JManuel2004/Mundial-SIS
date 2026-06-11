import useAnalysis from './hooks/useAnalysis'
import Header from './components/Header'
import MatchSelector from './components/MatchSelector'
import MatchCard from './components/MatchCard'
import StatsPanel from './components/StatsPanel'
import BettingRecommendation from './components/BettingRecommendation'
import LoadingSpinner from './components/LoadingSpinner'
import EmptyState from './components/EmptyState'

export default function App() {
  const {
    matches, selectedMatch, analysis, loading, matchesLoading,
    error, loadingMessage, selectMatch, analyze,
  } = useAnalysis()

  return (
    <div className="min-h-screen bg-navy-950 text-white flex flex-col font-sans">
      <Header matchCount={matches.length} />

      <div className="flex flex-1 overflow-hidden">
        {/* Sidebar */}
        <aside className="w-full md:w-80 lg:w-96 border-b md:border-b-0 md:border-r border-gray-800 bg-navy-900 overflow-y-auto max-h-[45vh] md:max-h-none shrink-0">
          {matchesLoading ? (
            <div className="flex items-center justify-center h-32">
              <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
            </div>
          ) : (
            <MatchSelector matches={matches} selectedMatch={selectedMatch} onSelect={selectMatch} />
          )}
        </aside>

        {/* Main content */}
        <main className="flex-1 overflow-y-auto">
          {error && (
            <div className="m-4 bg-red-950 border border-red-800 text-red-300 rounded-lg px-4 py-3 text-sm">
              {error}
            </div>
          )}

          {!selectedMatch && !error ? (
            <EmptyState />
          ) : selectedMatch && (
            <div className="p-4 md:p-6 space-y-4 max-w-4xl">
              <MatchCard
                match={selectedMatch}
                onAnalyze={analyze}
                loading={loading}
                analysisReady={!!analysis}
              />

              {loading && <LoadingSpinner message={loadingMessage} />}

              {!loading && analysis && (
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  {/* Left column: stats */}
                  <StatsPanel
                    homeStats={analysis.home_stats}
                    awayStats={analysis.away_stats}
                    h2h={analysis.h2h}
                  />
                  {/* Right column: recommendations */}
                  <BettingRecommendation
                    recommendation={analysis}
                    homeTeam={analysis.match?.home_team || selectedMatch?.home_team}
                    awayTeam={analysis.match?.away_team || selectedMatch?.away_team}
                  />
                </div>
              )}
            </div>
          )}

          {/* Footer */}
          {analysis && !loading && (
            <footer className="px-4 md:px-6 py-4 text-center text-gray-700 text-xs border-t border-gray-800 mt-4">
              Motor Dixon-Coles · Forma ponderada · Índice contextual · Solo con fines informativos
            </footer>
          )}
        </main>
      </div>
    </div>
  )
}
