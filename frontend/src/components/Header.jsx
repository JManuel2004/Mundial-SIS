export default function Header({ matchCount }) {
  return (
    <header className="bg-navy-800 border-b border-gray-800 px-4 md:px-6 py-3 flex items-center justify-between shrink-0 z-10">
      <div className="flex items-center gap-2.5">
        <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center">
          <svg viewBox="0 0 24 24" className="w-5 h-5 text-white fill-current">
            <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-1 14H9V8h2v8zm4 0h-2V8h2v8z"/>
          </svg>
        </div>
        <div>
          <span className="text-white font-bold text-lg tracking-tight">Scout<span className="text-blue-400">Bet</span></span>
          <span className="text-gray-600 text-xs ml-1 hidden sm:inline">análisis deportivo</span>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <div className="hidden sm:flex items-center gap-2 bg-navy-700 border border-gray-700 rounded-full px-3 py-1.5">
          <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse-slow" />
          <span className="text-gray-300 text-xs font-medium">Mundial 2026 · En curso</span>
        </div>
        {matchCount > 0 && (
          <div className="flex items-center gap-1.5 bg-navy-700 border border-gray-700 rounded-full px-3 py-1.5">
            <span className="text-blue-400 font-bold text-sm">{matchCount}</span>
            <span className="text-gray-400 text-xs">partidos</span>
          </div>
        )}
      </div>
    </header>
  )
}
