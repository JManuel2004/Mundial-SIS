"""
Fortalezas estáticas de equipos del Mundial 2026.

Fuente: Rankings FIFA + rendimiento en clasificatorias + historial reciente.
Última actualización: Junio 2026.

attack  — fuerza ofensiva relativa al promedio internacional (≈1.35 goles/partido)
defense — vulnerabilidad defensiva (menor = más sólida)
form    — índice de forma 0-100
"""

_LEAGUE_AVG = 1.35

_STRENGTHS = [
    # ── ÉLITE ESTRUCTURAL (UEFA/CONMEBOL top) ─────────────────────────────
    # Ventaja clara sobre el resto en ausencia de datos contundentes.
    {"names": ["Argentina"],                                         "attack": 2.05, "defense": 0.72, "form": 88},
    {"names": ["France", "Francia"],                                 "attack": 1.98, "defense": 0.74, "form": 84},
    {"names": ["England", "Inglaterra"],                             "attack": 1.90, "defense": 0.76, "form": 82},
    {"names": ["Spain", "España"],                                   "attack": 1.95, "defense": 0.74, "form": 85},
    {"names": ["Brazil", "Brasil"],                                  "attack": 1.98, "defense": 0.74, "form": 83},
    {"names": ["Portugal"],                                          "attack": 1.80, "defense": 0.82, "form": 82},
    {"names": ["Netherlands", "Países Bajos", "Holanda"],           "attack": 1.70, "defense": 0.85, "form": 79},
    {"names": ["Belgium", "Bélgica"],                                "attack": 1.65, "defense": 0.88, "form": 76},
    {"names": ["Germany", "Alemania"],                               "attack": 1.68, "defense": 0.85, "form": 78},
    {"names": ["Uruguay"],                                           "attack": 1.60, "defense": 0.88, "form": 75},
    # ── SEGUNDO TIER (FIFA 11-25) ─────────────────────────────────────────
    {"names": ["Italy", "Italia"],                                   "attack": 1.55, "defense": 0.85, "form": 74},
    {"names": ["Colombia"],                                          "attack": 1.60, "defense": 0.90, "form": 76},
    {"names": ["Croatia", "Croacia"],                                "attack": 1.50, "defense": 0.88, "form": 73},
    {"names": ["Morocco", "Marruecos"],                              "attack": 1.32, "defense": 0.96, "form": 70},
    {"names": ["Japan", "Japón"],                                    "attack": 1.36, "defense": 0.98, "form": 71},
    {"names": ["United States", "USA", "Estados Unidos"],           "attack": 1.45, "defense": 0.95, "form": 71},
    {"names": ["Switzerland", "Suiza"],                              "attack": 1.40, "defense": 0.90, "form": 70},
    {"names": ["Serbia"],                                            "attack": 1.45, "defense": 0.95, "form": 70},
    {"names": ["Mexico", "México"],                                  "attack": 1.40, "defense": 0.95, "form": 69},
    {"names": ["Senegal"],                                           "attack": 1.30, "defense": 1.00, "form": 67},
    {"names": ["Denmark", "Dinamarca"],                              "attack": 1.38, "defense": 0.92, "form": 68},
    {"names": ["Austria"],                                           "attack": 1.38, "defense": 0.95, "form": 68},
    {"names": ["South Korea", "Republic of Korea", "Corea del Sur"],"attack": 1.26, "defense": 1.02, "form": 65},
    {"names": ["Ecuador"],                                           "attack": 1.35, "defense": 0.98, "form": 66},
    {"names": ["Poland", "Polonia"],                                 "attack": 1.35, "defense": 0.98, "form": 65},
    # ── TERCER TIER (FIFA 26-45) ──────────────────────────────────────────
    {"names": ["Ukraine", "Ucrania"],                                "attack": 1.30, "defense": 1.00, "form": 64},
    {"names": ["Turkey", "Türkiye", "Turquía"],                     "attack": 1.30, "defense": 1.00, "form": 64},
    {"names": ["Iran"],                                              "attack": 1.20, "defense": 1.06, "form": 61},
    {"names": ["Canada"],                                            "attack": 1.26, "defense": 1.04, "form": 62},
    {"names": ["Australia"],                                         "attack": 1.18, "defense": 1.08, "form": 60},
    {"names": ["Nigeria"],                                           "attack": 1.22, "defense": 1.10, "form": 61},
    {"names": ["Ivory Coast", "Côte d'Ivoire", "Costa de Marfil"],  "attack": 1.20, "defense": 1.10, "form": 60},
    {"names": ["Chile"],                                             "attack": 1.20, "defense": 1.08, "form": 57},
    {"names": ["Venezuela"],                                         "attack": 1.20, "defense": 1.08, "form": 58},
    {"names": ["Peru", "Perú"],                                      "attack": 1.22, "defense": 1.05, "form": 60},
    {"names": ["Paraguay"],                                          "attack": 1.18, "defense": 1.08, "form": 57},
    {"names": ["Algeria", "Argelia"],                                "attack": 1.20, "defense": 1.08, "form": 58},
    {"names": ["Tunisia", "Túnez"],                                  "attack": 1.20, "defense": 1.05, "form": 59},
    {"names": ["Egypt", "Egipto"],                                   "attack": 1.18, "defense": 1.10, "form": 56},
    {"names": ["Hungary", "Hungría"],                                "attack": 1.25, "defense": 1.00, "form": 63},
    {"names": ["Scotland", "Escocia"],                               "attack": 1.22, "defense": 1.05, "form": 60},
    {"names": ["DR Congo"],                                          "attack": 1.12, "defense": 1.15, "form": 52},
    {"names": ["Cameroon", "Camerún"],                               "attack": 1.15, "defense": 1.12, "form": 54},
    # ── CUARTO TIER (FIFA 46+) ────────────────────────────────────────────
    {"names": ["Qatar"],                                             "attack": 1.15, "defense": 1.10, "form": 55},
    {"names": ["Saudi Arabia", "Arabia Saudita"],                    "attack": 1.15, "defense": 1.12, "form": 54},
    {"names": ["Ghana"],                                             "attack": 1.15, "defense": 1.12, "form": 54},
    {"names": ["Jordan", "Jordania"],                                "attack": 1.10, "defense": 1.15, "form": 52},
    {"names": ["Iraq"],                                              "attack": 1.10, "defense": 1.15, "form": 51},
    {"names": ["Indonesia"],                                         "attack": 1.05, "defense": 1.22, "form": 47},
    {"names": ["New Zealand", "Nueva Zelanda"],                      "attack": 1.05, "defense": 1.18, "form": 49},
    {"names": ["Honduras"],                                          "attack": 1.08, "defense": 1.18, "form": 50},
    {"names": ["Panama", "Panamá"],                                  "attack": 1.08, "defense": 1.15, "form": 51},
    {"names": ["Costa Rica"],                                        "attack": 1.10, "defense": 1.15, "form": 52},
    {"names": ["Bolivia"],                                           "attack": 1.05, "defense": 1.20, "form": 48},
    {"names": ["South Africa", "Sudáfrica"],                        "attack": 1.10, "defense": 1.18, "form": 50},
]

# Build lookup index: lowercase name → entry
_INDEX: dict[str, dict] = {}
for _s in _STRENGTHS:
    for _n in _s["names"]:
        _INDEX[_n.lower().strip()] = _s


def get_team_strength(team_name: str) -> dict:
    """Returns static FIFA-based strength for a team, with partial-match fallback."""
    key = team_name.lower().strip()
    if key in _INDEX:
        return _INDEX[key]
    # Partial match
    for name, strength in _INDEX.items():
        if name in key or key in name:
            return strength
    # Default: average team
    return {"names": [team_name], "attack": 1.20, "defense": 1.08, "form": 57.0}


def get_avg_goals_from_strength(team_name: str) -> dict:
    """
    Converts team strength to avg_goals_scored / avg_goals_conceded
    as expected by the Poisson engine's _build_stats_for_poisson.
    """
    s = get_team_strength(team_name)
    return {
        "avg_goals_scored":   round(s["attack"]  * _LEAGUE_AVG, 3),
        "avg_goals_conceded": round(s["defense"] * _LEAGUE_AVG, 3),
    }


def get_form_index_from_strength(team_name: str) -> float:
    return float(get_team_strength(team_name).get("form", 57.0))
