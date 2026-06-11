from typing import List, Dict, Any, Optional


def _result_for_team(match: dict, team_id: int) -> tuple[str, int, int]:
    home_id = match.get("homeTeam", {}).get("id")
    score = match.get("score", {})
    full = score.get("fullTime", {})
    home_goals = full.get("home") or 0
    away_goals = full.get("away") or 0

    if team_id == home_id:
        scored, conceded = home_goals, away_goals
    else:
        scored, conceded = away_goals, home_goals

    if scored > conceded:
        return "W", scored, conceded
    elif scored == conceded:
        return "D", scored, conceded
    else:
        return "L", scored, conceded


def compute_team_stats(
    team_name: str,
    team_id: int,
    matches_data: dict,
    standing: dict = None,
) -> dict:
    finished = [
        m for m in matches_data.get("matches", [])
        if m.get("status") == "FINISHED"
    ]
    finished.sort(key=lambda m: m.get("utcDate", ""), reverse=True)

    last_10 = finished[:10]
    last_5 = last_10[:5]

    last_5_results = []
    last_5_goals_scored = []
    last_5_goals_conceded = []
    form_points = 0
    clean_sheets = 0

    for m in last_5:
        r, scored, conceded = _result_for_team(m, team_id)
        last_5_results.append(r)
        last_5_goals_scored.append(scored)
        last_5_goals_conceded.append(conceded)
        if r == "W":
            form_points += 3
        elif r == "D":
            form_points += 1
        if conceded == 0:
            clean_sheets += 1

    total_scored = sum(_result_for_team(m, team_id)[1] for m in last_10)
    total_conceded = sum(_result_for_team(m, team_id)[2] for m in last_10)
    n = len(last_10) or 1

    wins = sum(1 for m in last_10 if _result_for_team(m, team_id)[0] == "W")
    win_rate = round(wins / n, 2)

    # Consecutive win streak
    win_streak = 0
    for m in finished:
        r, _, _ = _result_for_team(m, team_id)
        if r == "W":
            win_streak += 1
        else:
            break

    # Consecutive unbeaten streak
    unbeaten_streak = 0
    for m in finished:
        r, _, _ = _result_for_team(m, team_id)
        if r != "L":
            unbeaten_streak += 1
        else:
            break

    # First half goals and first goal proxy
    goals_first_half = []
    goals_second_half = []
    first_goal_count = 0
    first_goal_total = 0

    for m in last_10:
        ht = m.get("score", {}).get("halfTime") or {}
        ft = m.get("score", {}).get("fullTime") or {}
        home_id_m = m.get("homeTeam", {}).get("id")

        if team_id == home_id_m:
            ht_scored = ht.get("home") or 0
            ft_scored = ft.get("home") or 0
        else:
            ht_scored = ht.get("away") or 0
            ft_scored = ft.get("away") or 0

        if ft_scored is not None and ht_scored is not None:
            goals_first_half.append(ht_scored)
            goals_second_half.append(max(ft_scored - ht_scored, 0))

        total_goals = (ft.get("home") or 0) + (ft.get("away") or 0)
        if total_goals > 0 and ht:
            first_goal_total += 1
            if ht_scored > 0:
                first_goal_count += 1

    # Group standing context
    group_position = None
    group_context = None
    if standing:
        group_position = standing.get("position")
        points = standing.get("points", 0)
        played = standing.get("playedGames", 0)
        remaining = max(3 - played, 0)

        if played == 0:
            group_context = "Primer partido del torneo"
        elif group_position == 1 and points >= 6:
            group_context = "Líder del grupo, prácticamente clasificado"
        elif group_position <= 2 and remaining == 0:
            group_context = "Clasificado a la siguiente ronda"
        elif group_position > 2 and remaining == 0:
            group_context = "Eliminado del torneo"
        elif group_position <= 2:
            group_context = f"En zona de clasificación con {points} pts"
        else:
            group_context = f"Fuera de clasificación con {points} pts, necesita ganar"

    return {
        "team_name": team_name,
        "last_5_results": last_5_results,
        "last_5_goals_scored": last_5_goals_scored,
        "last_5_goals_conceded": last_5_goals_conceded,
        "avg_goals_scored": round(total_scored / n, 2),
        "avg_goals_conceded": round(total_conceded / n, 2),
        "win_rate": win_rate,
        "clean_sheets": clean_sheets,
        "form_points": form_points,
        "win_streak": win_streak,
        "unbeaten_streak": unbeaten_streak,
        "first_goal_pct": round(first_goal_count / first_goal_total, 2) if first_goal_total > 0 else None,
        "avg_goals_first_half": round(sum(goals_first_half) / len(goals_first_half), 2) if goals_first_half else None,
        "avg_goals_second_half": round(sum(goals_second_half) / len(goals_second_half), 2) if goals_second_half else None,
        "group_position": group_position,
        "group_context": group_context,
    }


def compute_h2h(home_team: str, away_team: str, h2h_data: dict) -> dict:
    matches = h2h_data.get("matches", [])
    aggregations = h2h_data.get("aggregates", {})

    home_team_id = aggregations.get("homeTeam", {}).get("id")
    away_team_id = aggregations.get("awayTeam", {}).get("id")

    home_wins = 0
    away_wins = 0
    draws = 0
    total_goals = 0

    for m in matches:
        score = m.get("score", {}).get("fullTime", {})
        hg = score.get("home") or 0
        ag = score.get("away") or 0
        total_goals += hg + ag

        home_id = m.get("homeTeam", {}).get("id")
        away_id = m.get("awayTeam", {}).get("id")

        if hg > ag:
            if home_id == home_team_id:
                home_wins += 1
            else:
                away_wins += 1
        elif ag > hg:
            if away_id == away_team_id:
                away_wins += 1
            else:
                home_wins += 1
        else:
            draws += 1

    total = len(matches) or 1
    last_3 = []
    for m in matches[-3:]:
        score = m.get("score", {}).get("fullTime", {})
        hg = score.get("home") or 0
        ag = score.get("away") or 0
        hn = m.get("homeTeam", {}).get("shortName") or m.get("homeTeam", {}).get("name", "?")
        an = m.get("awayTeam", {}).get("shortName") or m.get("awayTeam", {}).get("name", "?")
        last_3.append(f"{hn} {hg}-{ag} {an}")

    return {
        "total_matches": len(matches),
        "home_wins": home_wins,
        "away_wins": away_wins,
        "draws": draws,
        "avg_goals_per_match": round(total_goals / total, 2),
        "last_3_results": last_3,
    }


def _normalize(value: float, min_v: float = 0.50, max_v: float = 0.85) -> float:
    return round(min(max_v, max(min_v, value)), 2)


def compute_betting_recommendation(home_stats: dict, away_stats: dict, h2h: dict) -> dict:
    max_form = 15
    home_form_score = (home_stats["form_points"] / max_form) * 0.40
    away_form_score = (away_stats["form_points"] / max_form) * 0.40

    home_diff = home_stats["avg_goals_scored"] - home_stats["avg_goals_conceded"]
    away_diff = away_stats["avg_goals_scored"] - away_stats["avg_goals_conceded"]
    max_diff = 3.0
    home_diff_score = ((home_diff + max_diff) / (2 * max_diff)) * 0.30
    away_diff_score = ((away_diff + max_diff) / (2 * max_diff)) * 0.30

    total_h2h = h2h["total_matches"] or 1
    home_h2h_score = (h2h["home_wins"] / total_h2h) * 0.30
    away_h2h_score = (h2h["away_wins"] / total_h2h) * 0.30

    home_total = home_form_score + home_diff_score + home_h2h_score
    away_total = away_form_score + away_diff_score + away_h2h_score
    diff_1x2 = home_total - away_total

    if diff_1x2 > 0.15:
        rec_1x2 = "1"
        reasoning_1x2 = f"{home_stats['team_name']} presenta mejor forma y estadísticas globales."
    elif diff_1x2 < -0.15:
        rec_1x2 = "2"
        reasoning_1x2 = f"{away_stats['team_name']} muestra mayor solidez en los datos analizados."
    else:
        rec_1x2 = "X"
        reasoning_1x2 = "Los equipos están muy equilibrados en todos los indicadores."

    conf_1x2 = _normalize(0.50 + abs(diff_1x2) * 2)

    combined_avg_conceded = (home_stats["avg_goals_conceded"] + away_stats["avg_goals_conceded"]) / 2
    both_score = home_stats["avg_goals_conceded"] > 0.8 and away_stats["avg_goals_conceded"] > 0.8
    conf_bts = _normalize(0.50 + abs(combined_avg_conceded - 0.8) * 0.25)

    avg_combined = (
        home_stats["avg_goals_scored"]
        + away_stats["avg_goals_scored"]
        + home_stats["avg_goals_conceded"]
        + away_stats["avg_goals_conceded"]
    ) / 2
    over = avg_combined > 2.5
    conf_ou = _normalize(0.50 + abs(avg_combined - 2.5) * 0.15)

    # Risk level based on data quality
    has_limited_data = (
        len(home_stats["last_5_results"]) < 3
        or len(away_stats["last_5_results"]) < 3
        or h2h["total_matches"] == 0
    )
    if has_limited_data:
        risk_level = "ALTO"
    elif abs(diff_1x2) < 0.05:
        risk_level = "MEDIO"
    else:
        risk_level = "BAJO"

    # Key factors from stats
    key_factors = []
    if home_stats["win_streak"] >= 3:
        key_factors.append(f"{home_stats['team_name']} lleva {home_stats['win_streak']} victorias consecutivas")
    if away_stats["win_streak"] >= 3:
        key_factors.append(f"{away_stats['team_name']} lleva {away_stats['win_streak']} victorias consecutivas")
    if home_stats["clean_sheets"] >= 3:
        key_factors.append(f"{home_stats['team_name']} muestra solidez defensiva ({home_stats['clean_sheets']} porterías a cero)")
    if away_stats["clean_sheets"] >= 3:
        key_factors.append(f"{away_stats['team_name']} muestra solidez defensiva ({away_stats['clean_sheets']} porterías a cero)")
    if h2h["total_matches"] >= 3:
        key_factors.append(f"Historial H2H: {h2h['home_wins']}V-{h2h['draws']}E-{h2h['away_wins']}D en {h2h['total_matches']} enfrentamientos")
    if avg_combined > 3.0:
        key_factors.append(f"Partidos con alto promedio de goles ({avg_combined:.1f} por partido)")
    if not key_factors:
        key_factors.append("Datos insuficientes para factores adicionales")

    markets = [
        ("Resultado 1X2", "1" if rec_1x2 == "1" else ("X" if rec_1x2 == "X" else "2"), conf_1x2),
        ("Ambos Anotan", "Sí" if both_score else "No", conf_bts),
        ("Más/Menos 2.5", "over" if over else "under", conf_ou),
    ]
    best = max(markets, key=lambda x: x[2])

    return {
        "result_1x2": {
            "recommendation": rec_1x2,
            "confidence": conf_1x2,
            "reasoning": reasoning_1x2,
        },
        "both_teams_score": {
            "recommendation": both_score,
            "confidence": conf_bts,
            "reasoning": f"Promedio combinado goles recibidos: {combined_avg_conceded:.2f}/partido.",
        },
        "over_under_2_5": {
            "recommendation": "over" if over else "under",
            "confidence": conf_ou,
            "reasoning": f"Promedio combinado goles por partido: {avg_combined:.2f}.",
        },
        "best_bet": {
            "market": best[0],
            "pick": best[1],
            "confidence": best[2],
            "summary": f"La apuesta con mayor confianza es {best[0]}: {best[1]} ({int(best[2]*100)}%).",
        },
        "analysis_narrative": "",
        "key_factors": key_factors,
        "risk_level": risk_level,
        "value_bet": best[0] if best[2] > 0.75 else None,
        "warning": "Datos históricos limitados para este partido." if has_limited_data else None,
        "ai_powered": False,
    }
