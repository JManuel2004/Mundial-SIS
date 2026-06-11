function SkeletonBlock({ className }) {
  return <div className={`bg-navy-700 rounded animate-pulse ${className}`} />
}

export default function LoadingSpinner({ message }) {
  return (
    <div className="space-y-4 animate-fade-in">
      {/* Match header skeleton */}
      <div className="bg-navy-800 border border-gray-800 rounded-xl p-6">
        <div className="flex items-center justify-around">
          <div className="flex flex-col items-center gap-3">
            <SkeletonBlock className="w-16 h-16 rounded-full" />
            <SkeletonBlock className="w-24 h-4" />
          </div>
          <SkeletonBlock className="w-8 h-6" />
          <div className="flex flex-col items-center gap-3">
            <SkeletonBlock className="w-16 h-16 rounded-full" />
            <SkeletonBlock className="w-24 h-4" />
          </div>
        </div>
      </div>

      {/* Stats skeleton */}
      <div className="bg-navy-800 border border-gray-800 rounded-xl p-6 space-y-4">
        <SkeletonBlock className="w-40 h-5" />
        {[1, 2, 3, 4].map(i => (
          <div key={i} className="flex items-center gap-3">
            <SkeletonBlock className="w-8 h-3 rounded-full" />
            <SkeletonBlock className="flex-1 h-1.5 rounded-full" />
            <SkeletonBlock className="w-8 h-3 rounded-full" />
          </div>
        ))}
      </div>

      {/* Betting cards skeleton */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {[1, 2, 3].map(i => (
          <div key={i} className="bg-navy-800 border border-gray-800 rounded-xl p-4 space-y-3">
            <SkeletonBlock className="w-24 h-3" />
            <SkeletonBlock className="w-12 h-8" />
            <SkeletonBlock className="w-full h-2 rounded-full" />
            <SkeletonBlock className="w-3/4 h-3" />
          </div>
        ))}
      </div>

      <div className="text-center text-blue-400 text-sm font-medium animate-pulse mt-2">
        {message || 'Analizando...'}
      </div>
    </div>
  )
}
