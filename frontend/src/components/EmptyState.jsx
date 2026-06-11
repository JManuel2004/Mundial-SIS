export default function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center h-full min-h-[400px] text-center px-6">
      <div className="w-16 h-16 rounded-2xl bg-navy-700 border border-gray-700 flex items-center justify-center mb-4">
        <svg viewBox="0 0 24 24" className="w-8 h-8 text-blue-400 fill-current">
          <path d="M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm-7 14l-5-5 1.41-1.41L12 14.17l7.59-7.59L21 8l-9 9z"/>
        </svg>
      </div>
      <h2 className="text-white font-semibold text-xl mb-2">Selecciona un partido</h2>
      <p className="text-gray-500 text-sm max-w-xs">
        Elige un partido del Mundial 2026 en el panel izquierdo para ver el análisis estadístico y las recomendaciones de apuesta.
      </p>
    </div>
  )
}
