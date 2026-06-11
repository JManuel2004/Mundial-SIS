"""
Dixon-Coles model — variante mejorada del modelo de Poisson para predicción de fútbol.

Referencia:
    Dixon, M.J. & Coles, S.G. (1997). "Modelling Association Football Scores and
    Inefficiencies in the Football Betting Market." Applied Statistics, 46(2), 265-280.

El modelo corrige la subestimación de resultados de pocos goles (0-0, 1-0, 0-1, 1-1)
mediante el parámetro de correlación ρ (rho), derivado empíricamente de datos reales.

Pipeline:
  1. Estimar fuerza ofensiva y defensiva de cada equipo
  2. Calcular goles esperados (λ) con factor de ventaja local
  3. Construir matriz de probabilidades de marcadores usando Poisson + corrección DC
  4. Extraer probabilidades de mercados: 1X2, Over/Under 2.5, Ambos Anotan
"""

import numpy as np
from scipy.stats import poisson
import logging

logger = logging.getLogger(__name__)

# Promedio de goles por equipo por partido en fútbol internacional (FIFA)
_LEAGUE_AVG = 1.35

# Parámetro de correlación ρ de Dixon-Coles
# Valor negativo: los resultados de pocos goles son más frecuentes que lo que predice Poisson puro
_RHO = -0.13

# Ventaja de local para sede neutral (la mayoría de partidos del Mundial 2026)
_HOME_ADV_NEUTRAL = 1.00
# Las selecciones anfitrionas (México, EEUU, Canadá) tienen ventaja de local real
_HOME_ADV_HOST = 1.15
_HOST_CODES = {"MEX", "USA", "CAN"}


def _tau(i: int, j: int, lam: float, mu: float, rho: float) -> float:
    """
    Factor de corrección τ de Dixon-Coles para marcadores bajos.

    Ajusta la probabilidad de Poisson estándar para los 4 resultados
    donde la distribución subestima la frecuencia real:
        τ(0,0) = 1 - λμρ
        τ(1,0) = 1 + μρ
        τ(0,1) = 1 + λρ
        τ(1,1) = 1 - ρ
        τ(i,j) = 1  para i+j > 2
    """
    if i == 0 and j == 0:
        return 1.0 - lam * mu * rho
    if i == 1 and j == 0:
        return 1.0 + mu * rho
    if i == 0 and j == 1:
        return 1.0 + lam * rho
    if i == 1 and j == 1:
        return 1.0 - rho
    return 1.0


def estimate_strengths(avg_scored: float, avg_conceded: float) -> tuple[float, float]:
    """
    Calcula la fuerza ofensiva y defensiva relativa a la media de la liga.

    attack_strength  = goals_scored_avg  / league_avg
    defense_strength = goals_conceded_avg / league_avg

    Valores > 1.0 → por encima de la media | < 1.0 → por debajo
    """
    attack = max(avg_scored / _LEAGUE_AVG, 0.10)
    defense = max(avg_conceded / _LEAGUE_AVG, 0.10)
    return round(attack, 4), round(defense, 4)


def compute_lambdas(
    home_stats: dict,
    away_stats: dict,
    home_code: str | None = None,
) -> tuple[float, float]:
    """
    Calcula los goles esperados (λ) para cada equipo.

    Fórmula Dixon-Coles:
        λ_home = attack_home × defense_away × home_advantage × league_avg
        λ_away = attack_away × defense_home × league_avg
    """
    home_att, home_def = estimate_strengths(
        home_stats.get("avg_goals_scored", _LEAGUE_AVG),
        home_stats.get("avg_goals_conceded", _LEAGUE_AVG),
    )
    away_att, away_def = estimate_strengths(
        away_stats.get("avg_goals_scored", _LEAGUE_AVG),
        away_stats.get("avg_goals_conceded", _LEAGUE_AVG),
    )

    home_adv = _HOME_ADV_HOST if home_code in _HOST_CODES else _HOME_ADV_NEUTRAL

    lam = home_att * away_def * home_adv * _LEAGUE_AVG
    mu = away_att * home_def * _LEAGUE_AVG

    # Acotar a rango razonable
    lam = float(np.clip(lam, 0.20, 5.0))
    mu = float(np.clip(mu, 0.20, 5.0))

    return round(lam, 4), round(mu, 4), home_att, home_def, away_att, away_def


def build_score_matrix(lam: float, mu: float, max_goals: int = 7) -> np.ndarray:
    """
    Construye la matriz de probabilidades Dixon-Coles para todos los marcadores.

    matrix[i][j] = P(local anota i goles, visitante anota j goles)

    Usa la corrección τ para marcadores con ≤ 2 goles totales.
    """
    matrix = np.zeros((max_goals, max_goals))

    for i in range(max_goals):
        for j in range(max_goals):
            p_i = poisson.pmf(i, lam)   # P(local = i)
            p_j = poisson.pmf(j, mu)    # P(visitante = j)
            correction = _tau(i, j, lam, mu, _RHO)
            matrix[i, j] = p_i * p_j * correction

    # Normalizar para que las probabilidades sumen 1
    total = matrix.sum()
    if total > 0:
        matrix /= total

    return matrix


def extract_market_probs(matrix: np.ndarray) -> dict:
    """
    Extrae probabilidades de los mercados estándar de apuestas desde la matriz.

    Mercados calculados:
        - 1X2 (victoria local, empate, victoria visitante)
        - Over/Under 2.5 goles
        - Ambos Anotan (GG/NG)
    """
    n = matrix.shape[0]
    home_win = draw = away_win = over25 = bts = 0.0

    for i in range(n):
        for j in range(n):
            p = float(matrix[i, j])
            if i > j:
                home_win += p
            elif i == j:
                draw += p
            else:
                away_win += p
            if i + j > 2:
                over25 += p
            if i > 0 and j > 0:
                bts += p

    return {
        "home_win": round(home_win, 4),
        "draw":     round(draw, 4),
        "away_win": round(away_win, 4),
        "over_25":  round(over25, 4),
        "under_25": round(1.0 - over25, 4),
        "bts":      round(bts, 4),
        "no_bts":   round(1.0 - bts, 4),
    }


def get_top_scores(matrix: np.ndarray, top_n: int = 9) -> list[dict]:
    """
    Devuelve los N marcadores más probables ordenados de mayor a menor probabilidad.
    """
    scores = []
    n = matrix.shape[0]
    for i in range(n):
        for j in range(n):
            scores.append({
                "score":       f"{i}-{j}",
                "home":        i,
                "away":        j,
                "probability": round(float(matrix[i, j]), 4),
            })
    scores.sort(key=lambda x: x["probability"], reverse=True)
    return scores[:top_n]


def run_poisson_engine(
    home_stats: dict,
    away_stats: dict,
    home_team_code: str | None = None,
    away_team_code: str | None = None,
) -> dict:
    """
    Punto de entrada principal del motor Poisson / Dixon-Coles.

    Retorna:
        - Goles esperados (lambda_home, lambda_away)
        - Parámetros de fuerza ofensiva y defensiva por equipo
        - Probabilidades de todos los mercados
        - Top 9 marcadores más probables
    """
    lam, mu, h_att, h_def, a_att, a_def = compute_lambdas(
        home_stats, away_stats, home_code=home_team_code
    )

    matrix = build_score_matrix(lam, mu)
    probs = extract_market_probs(matrix)
    top_scores = get_top_scores(matrix)

    logger.debug(
        "[Poisson] λ_home=%.3f λ_away=%.3f → P(1)=%.3f P(X)=%.3f P(2)=%.3f",
        lam, mu, probs["home_win"], probs["draw"], probs["away_win"],
    )

    return {
        "lambda_home":    lam,
        "lambda_away":    mu,
        "home_attack":    h_att,
        "home_defense":   h_def,
        "away_attack":    a_att,
        "away_defense":   a_def,
        "probabilities":  probs,
        "top_scores":     top_scores,
    }
