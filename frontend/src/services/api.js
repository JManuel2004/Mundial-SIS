const API_BASE = 'http://localhost:8000/api'

export const fetchMatches = () =>
  fetch(`${API_BASE}/matches`).then(r => r.json())

export const fetchAnalysis = (matchId) =>
  fetch(`${API_BASE}/analysis/${matchId}`).then(r => r.json())
