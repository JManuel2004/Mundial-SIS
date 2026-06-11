import os
import json
import anthropic


class AIService:
    def __init__(self):
        api_key = os.getenv("ANTHROPIC_API_KEY")
        self.enabled = bool(api_key)
        self.client = anthropic.AsyncAnthropic(api_key=api_key) if api_key else None

    async def enhance_analysis(self, stats_data: dict) -> dict:
        if not self.enabled or not self.client:
            self._apply_stat_fallback(stats_data)
            return stats_data
        try:
            prompt = self._build_prompt(stats_data)
            message = await self.client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=1800,
                messages=[{"role": "user", "content": prompt}],
            )
            text = message.content[0].text.strip()
            if text.startswith("```"):
                parts = text.split("```")
                text = parts[1]
                if text.startswith("json"):
                    text = text[4:]
                text = text.strip()

            ai = json.loads(text)
            rec = stats_data["betting_recommendation"]

            rec["analysis_narrative"] = ai.get("analysis_narrative", "")
            rec["key_factors"] = ai.get("key_factors", [])
            rec["risk_level"] = ai.get("risk_level", "MEDIO")
            rec["warning"] = ai.get("warning")
            rec["ai_powered"] = True

            for market in ("result_1x2", "both_teams_score", "over_under_2_5"):
                if market in ai:
                    r = ai[market]
                    rec[market]["reasoning"] = r.get("reasoning", rec[market]["reasoning"])
                    conf = r.get("confidence")
                    if conf is not None:
                        rec[market]["confidence"] = float(conf)
                    new_rec = r.get("recommendation")
                    if new_rec is not None:
                        if market == "both_teams_score" and isinstance(new_rec, str):
                            new_rec = new_rec.lower() == "true"
                        rec[market]["recommendation"] = new_rec

            self._recalculate_best_bet(rec)
            self._mark_value_bet(rec)

        except Exception as e:
            self._apply_stat_fallback(stats_data)
            stats_data["betting_recommendation"]["warning"] = (
                f"Análisis estadístico (IA no disponible temporalmente)"
            )
        return stats_data

    def _apply_stat_fallback(self, stats_data: dict):
        rec = stats_data["betting_recommendation"]
        rec.setdefault("analysis_narrative", "")
        rec.setdefault("key_factors", [])
        rec.setdefault("risk_level", "MEDIO")
        rec.setdefault("warning", None)
        rec["ai_powered"] = False
        self._mark_value_bet(rec)

    def _mark_value_bet(self, rec: dict):
        markets = [
            ("Resultado 1X2", rec["result_1x2"]),
            ("Ambos Anotan", rec["both_teams_score"]),
            ("Más/Menos 2.5", rec["over_under_2_5"]),
        ]
        best = max(markets, key=lambda x: x[1]["confidence"])
        rec["value_bet"] = best[0] if best[1]["confidence"] > 0.75 else None
        self._recalculate_best_bet(rec)

    def _recalculate_best_bet(self, rec: dict):
        def fmt(market, r):
            if market == "result_1x2":
                return {"1": "Local", "X": "Empate", "2": "Visitante"}.get(r, r)
            if market == "both_teams_score":
                return "Sí" if r else "No"
            return "Más de 2.5" if r == "over" else "Menos de 2.5"

        markets = [
            ("Resultado 1X2", "result_1x2"),
            ("Ambos Anotan", "both_teams_score"),
            ("Más/Menos 2.5", "over_under_2_5"),
        ]
        best_name, best_key = max(markets, key=lambda x: rec[x[1]]["confidence"])
        best = rec[best_key]
        pick = fmt(best_key, best["recommendation"])
        rec["best_bet"] = {
            "market": best_name,
            "pick": pick,
            "confidence": best["confidence"],
            "summary": f"La apuesta con mayor confianza es {best_name}: {pick} ({int(best['confidence']*100)}%).",
        }

    def _build_prompt(self, data: dict) -> str:
        match = data["match"]
        home = data["home_stats"]
        away = data["away_stats"]
        h2h = data["h2h"]
        rec = data["betting_recommendation"]

        def team_block(t: dict, role: str) -> str:
            lines = [
                f"ESTADÍSTICAS {t['team_name'].upper()} ({role}):",
                f"- Forma últimos 5: {' '.join(t['last_5_results'])} | Puntos: {t['form_points']}/15",
                f"- Goles anotados/partido: {t['avg_goals_scored']} | Recibidos: {t['avg_goals_conceded']}",
                f"- Tasa victorias: {int(t['win_rate']*100)}% | Porterías a cero: {t['clean_sheets']}",
            ]
            if t.get("win_streak"):
                lines.append(f"- Racha victorias consecutivas: {t['win_streak']}")
            if t.get("unbeaten_streak"):
                lines.append(f"- Racha sin perder: {t['unbeaten_streak']} partidos")
            if t.get("first_goal_pct") is not None:
                lines.append(f"- % partidos donde marcó en 1ª mitad: {int(t['first_goal_pct']*100)}%")
            if t.get("avg_goals_first_half") is not None:
                lines.append(f"- Goles 1ª mitad/partido: {t['avg_goals_first_half']} | 2ª: {t.get('avg_goals_second_half', '?')}")
            if t.get("group_position"):
                lines.append(f"- Posición en grupo: {t['group_position']}ª")
            if t.get("group_context"):
                lines.append(f"- Contexto: {t['group_context']}")
            return "\n".join(lines)

        return f"""Eres un analista deportivo experto con 20 años de experiencia en apuestas profesionales de fútbol a nivel internacional. Tu análisis es preciso, objetivo y está basado en datos estadísticos.

PARTIDO: {match['home_team']} vs {match['away_team']}
Competición: Mundial 2026 | Fase: {match.get('stage', 'N/A')} | Grupo: {match.get('group', 'N/A')}
Fecha: {match.get('date', 'N/A')}

{team_block(home, 'LOCAL')}

{team_block(away, 'VISITANTE')}

HISTORIAL H2H:
- Total enfrentamientos disponibles: {h2h['total_matches']}
- Victorias {match['home_team']}: {h2h['home_wins']} | Victorias {match['away_team']}: {h2h['away_wins']} | Empates: {h2h['draws']}
- Promedio goles/partido H2H: {h2h['avg_goals_per_match']}
- Últimos resultados: {', '.join(h2h['last_3_results']) if h2h['last_3_results'] else 'No disponibles'}

REFERENCIA ESTADÍSTICA (algoritmo actual):
- 1X2: {rec['result_1x2']['recommendation']} ({int(rec['result_1x2']['confidence']*100)}%) | BTS: {'Sí' if rec['both_teams_score']['recommendation'] else 'No'} ({int(rec['both_teams_score']['confidence']*100)}%) | O/U 2.5: {rec['over_under_2_5']['recommendation']} ({int(rec['over_under_2_5']['confidence']*100)}%)

Analiza forma reciente, H2H, contexto del torneo (si es fase de grupos o eliminatoria, qué se juega cada equipo), patrones de goles, tendencias defensivas y ofensivas. Responde ÚNICAMENTE con JSON válido, sin texto adicional:

{{
  "analysis_narrative": "Párrafo de 3-5 líneas en español con análisis narrativo profesional. Incluye contexto del torneo, fortalezas/debilidades clave y perspectiva táctica.",
  "key_factors": ["Factor determinante 1", "Factor determinante 2", "Factor determinante 3", "Factor determinante 4"],
  "risk_level": "BAJO",
  "result_1x2": {{"recommendation": "1", "confidence": 0.68, "reasoning": "Explicación concisa en español"}},
  "both_teams_score": {{"recommendation": true, "confidence": 0.62, "reasoning": "Explicación concisa en español"}},
  "over_under_2_5": {{"recommendation": "over", "confidence": 0.60, "reasoning": "Explicación concisa en español"}},
  "warning": null
}}

Usa "BAJO", "MEDIO" o "ALTO" para risk_level. Confidence entre 0.50 y 0.90."""
