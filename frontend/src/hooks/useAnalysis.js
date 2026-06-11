import { useState, useEffect } from 'react'
import { fetchMatches, fetchAnalysis } from '../services/api'

const LOADING_MESSAGES = [
  'Analizando forma reciente...',
  'Calculando historial H2H...',
  'Evaluando tendencias defensivas...',
  'Generando recomendación estadística...',
  'Consultando análisis IA...',
]

export default function useAnalysis() {
  const [matches, setMatches] = useState([])
  const [selectedMatch, setSelectedMatch] = useState(null)
  const [analysis, setAnalysis] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [loadingMessage, setLoadingMessage] = useState(LOADING_MESSAGES[0])
  const [matchesLoading, setMatchesLoading] = useState(true)

  useEffect(() => {
    fetchMatches()
      .then(data => {
        if (Array.isArray(data)) setMatches(data)
        else setError('No se pudo conectar con el servidor. Verifica que el backend esté corriendo.')
      })
      .catch(() => setError('No se pudo conectar con el servidor. Verifica que el backend esté corriendo.'))
      .finally(() => setMatchesLoading(false))
  }, [])

  useEffect(() => {
    if (!loading) return
    let i = 0
    const interval = setInterval(() => {
      i = (i + 1) % LOADING_MESSAGES.length
      setLoadingMessage(LOADING_MESSAGES[i])
    }, 1200)
    return () => clearInterval(interval)
  }, [loading])

  const selectMatch = (match) => {
    setSelectedMatch(match)
    setAnalysis(null)
    setError(null)
  }

  const analyze = async () => {
    if (!selectedMatch) return
    setLoading(true)
    setError(null)
    setLoadingMessage(LOADING_MESSAGES[0])
    try {
      const data = await fetchAnalysis(selectedMatch.id)
      if (data.error) {
        if (data.code === 'INSUFFICIENT_DATA') {
          setError('No hay suficientes datos para analizar este partido.')
        } else {
          setError('No se pudo conectar con el servidor. Verifica que el backend esté corriendo.')
        }
      } else {
        setAnalysis(data)
      }
    } catch {
      setError('No se pudo conectar con el servidor. Verifica que el backend esté corriendo.')
    } finally {
      setLoading(false)
    }
  }

  return {
    matches,
    selectedMatch,
    analysis,
    loading,
    matchesLoading,
    error,
    loadingMessage,
    selectMatch,
    analyze,
  }
}
