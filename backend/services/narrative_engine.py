"""
Motor narrativo — genera análisis en prosa de nivel profesional.

En lugar de texto generado por IA, este motor usa una biblioteca de +50 frases
estructuradas en plantillas. Cada análisis se construye seleccionando frases
según las probabilidades, el contexto y la forma del partido.

La narrativa tiene 4-6 oraciones distribuidas en:
    1. Presentación del contexto del partido
    2. Estado de forma de los equipos
    3. Ventaja estadística principal (con datos numéricos)
    4. Factores contextuales (necesidad, H2H, presión)
    5. Mercados secundarios (goles, BTS)
    6. Conclusión con nivel de riesgo
"""

import random
import logging

logger = logging.getLogger(__name__)

# ── Banco de frases por categoría ──────────────────────────────────────────

_INTRO_HOME_FAVORITE = [
    "{home} llega como favorito local a este encuentro con una probabilidad de victoria del {home_pct}%.",
    "Los números otorgan a {home} una ventaja clara en este partido: {home_pct}% de posibilidades de ganar.",
    "El modelo sitúa a {home} como el equipo más probable de llevarse los tres puntos ({home_pct}%).",
    "{home} parte con ventaja estadística en este duelo, con una probabilidad de ganar del {home_pct}%.",
]

_INTRO_AWAY_FAVORITE = [
    "Sorprendentemente, {away} sale como favorito en este partido pese a jugar como visitante ({away_pct}% de victoria).",
    "El modelo otorga la ventaja a {away} con un {away_pct}% de probabilidades de ganar.",
    "{away} llega como favorito a este enfrentamiento: el modelo le asigna un {away_pct}% de posibilidades de triunfo.",
]

_INTRO_BALANCED = [
    "El partido entre {home} y {away} se presenta muy equilibrado, con solo {diff} puntos porcentuales de diferencia entre las tres opciones.",
    "Este duelo entre {home} y {away} es uno de los más difíciles de predecir del torneo: probabilidades muy igualadas.",
    "Los modelos no son capaces de encontrar un claro favorito en este {home} vs {away}, lo que incrementa el riesgo de cualquier apuesta.",
]

_FORM_HOME_GOOD = [
    "{home} atraviesa su mejor momento del torneo con un índice de forma de {home_form}/100.",
    "El rendimiento reciente de {home} es sólido: {home_form}/100 en el índice de forma ponderado.",
    "{home} llega en excelente estado tras una racha positiva (forma: {home_form}/100).",
]

_FORM_HOME_BAD = [
    "{home} llega en un momento delicado: su índice de forma solo alcanza {home_form}/100.",
    "La racha reciente de {home} genera dudas: apenas {home_form}/100 en forma ponderada.",
    "{home} no atraviesa su mejor momento ({home_form}/100), lo que puede afectar su rendimiento.",
]

_FORM_AWAY_GOOD = [
    "Por su parte, {away} llega con buena dinámica: {away_form}/100 en forma ponderada.",
    "{away} presenta un rendimiento reciente destacado, con {away_form}/100 de forma ponderada.",
]

_FORM_AWAY_BAD = [
    "{away}, en cambio, llega con una racha irregular ({away_form}/100 en forma ponderada).",
    "El visitante {away} llega con dudas: solo {away_form}/100 en el índice de forma reciente.",
]

_STAT_ATTACK = [
    "El diferencial ofensivo es notable: {home} genera {lam_home:.2f} goles esperados frente a los {lam_away:.2f} de {away}.",
    "En términos de ataque proyectado, {home} supera a {away} con {lam_home:.2f} vs {lam_away:.2f} goles esperados.",
]

_STAT_ATTACK_AWAY = [
    "{away} es el equipo con mayor potencial ofensivo en esta eliminatoria: {lam_away:.2f} goles esperados frente a {lam_home:.2f} de {home}.",
]

_H2H_HOME = [
    "El historial directo favorece a {home}: {h2h_desc}.",
    "En el H2H, {h2h_desc} — un factor psicológico que el modelo ha tenido en cuenta.",
]

_H2H_AWAY = [
    "El historial habla en favor de {away}: {h2h_desc}.",
    "Los antecedentes directos benefician al visitante — {h2h_desc}.",
]

_H2H_NEUTRAL = [
    "El historial entre ambos es equilibrado ({h2h_desc}), sin que ninguno tenga ventaja psicológica clara.",
    "Los enfrentamientos previos no arrojan un dominador claro: {h2h_desc}.",
]

_NEED_HOME_MUST = [
    "{home} necesita la victoria para seguir vivo en el torneo, lo que puede aumentar su intensidad pero también sus riesgos defensivos.",
    "La presión de la necesidad pesa sobre {home}: debe ganar a toda costa, lo que puede desequilibrar su planteamiento.",
]

_NEED_AWAY_MUST = [
    "{away} también llega obligado a ganar, lo que convierte este partido en un duelo de todo o nada.",
    "El visitante {away} no puede permitirse otra derrota — la desesperación puede ser un arma de doble filo.",
]

_NEED_HOME_SAFE = [
    "{home} ya tiene el billete asegurado y puede permitirse gestionar sus recursos para la siguiente fase.",
    "La clasificación ya garantizada de {home} podría restarle intensidad frente a un {away} más motivado.",
]

_KNOCKOUT_NOTE = [
    "Al ser partido de eliminatoria directa, el empate no es una opción — esto reduce sensiblemente la probabilidad de ese resultado.",
    "En fase eliminatoria el empate significa prórroga y penales, por lo que ambos equipos buscarán decidir antes del tiempo reglamentario.",
]

_OVER_NOTE = [
    "El mercado de más de 2.5 goles tiene {over_pct}% de probabilidad, lo que lo convierte en una opción con valor estadístico.",
    "El modelo anticipa un partido con goles: {over_pct}% de posibilidades de superar los 2.5 tantos.",
]

_UNDER_NOTE = [
    "Se espera un partido de pocos goles: el modelo solo asigna {over_pct}% al Over 2.5.",
    "Tácticamente el encuentro promete ser cerrado: solo {over_pct}% de probabilidad de más de 2.5 goles.",
]

_BTS_NOTE = [
    "Que ambos equipos anoten es probable ({bts_pct}%), lo que puede incidir en mercados combinados.",
    "El mercado GG (ambos marcan) alcanza el {bts_pct}%, un valor a considerar en apuestas combinadas.",
]

_CONFIDENCE_HIGH = [
    "La alta confianza del análisis ({conf_pct}%) indica que los datos disponibles son suficientes para respaldar estas proyecciones.",
    "Con un {conf_pct}% de confianza del modelo, esta es una de las predicciones más sólidas de la jornada.",
]

_CONFIDENCE_MED = [
    "La confianza del modelo es moderada ({conf_pct}%): los datos son representativos pero no excepcionalmente abundantes.",
    "El análisis llega con una confianza del {conf_pct}%, aceptable aunque se recomienda precaución con las apuestas de alto riesgo.",
]

_CONFIDENCE_LOW = [
    "ADVERTENCIA: la confianza del modelo es baja ({conf_pct}%) por escasez de datos. Tomar estas proyecciones con reservas.",
    "La confianza del análisis es limitada ({conf_pct}%) — el número de partidos disponibles no permite alta precisión.",
]

_CONCLUSION_FAVORITE = [
    "En conjunto, {favorite} es la apuesta más respaldada por el modelo, aunque ningún resultado en fútbol está garantizado.",
    "El análisis estadístico apunta a {favorite} como el equipo con mayores garantías, con una ventaja clara sobre los demás resultados.",
]

_CONCLUSION_BALANCED = [
    "Dado el equilibrio estadístico, la estrategia más conservadora es apostar por mercados alternativos como Over/Under o BTS.",
    "En un partido tan igualado, los mercados de goles ofrecen más seguridad que el resultado directo.",
]


def _pick(phrases: list, **kwargs) -> str:
    return random.choice(phrases).format(**kwargs)


def _pct(prob: float) -> int:
    return round(prob * 100)


def generate_narrative(
    home_team: str,
    away_team: str,
    poisson: dict,
    form_home: dict,
    form_away: dict,
    context: dict,
    confidence: dict,
) -> str:
    """
    Genera una narrativa de 4-6 oraciones para el análisis del partido.

    Combina frases del banco según los valores estadísticos del modelo,
    asegurando variedad en cada generación gracias al uso de random.choice.
    """
    probs = context.get("adjusted_probabilities") or poisson.get("probabilities", {})
    hw = probs.get("home_win", 0.33)
    dr = probs.get("draw", 0.33)
    aw = probs.get("away_win", 0.33)
    over = probs.get("over_25", 0.50)
    bts  = probs.get("bts", 0.50)
    lam_h = poisson.get("lambda_home", 1.35)
    lam_a = poisson.get("lambda_away", 1.35)
    hfi = form_home.get("form_index", 50.0)
    afi = form_away.get("form_index", 50.0)
    conf = confidence.get("score", 0.70)
    h2h_desc = context.get("h2h_description", "")
    home_need = context.get("home_need", "neutro")
    away_need = context.get("away_need", "neutro")
    is_knockout = context.get("is_knockout", False)

    sentences = []

    # 1. Introducción con probabilidades
    diff = abs(_pct(hw) - _pct(aw))
    if diff < 8:
        sentences.append(_pick(_INTRO_BALANCED, home=home_team, away=away_team, diff=diff))
    elif hw >= aw:
        sentences.append(_pick(_INTRO_HOME_FAVORITE, home=home_team, home_pct=_pct(hw)))
    else:
        sentences.append(_pick(_INTRO_AWAY_FAVORITE, away=away_team, away_pct=_pct(aw)))

    # 2. Estado de forma
    if hfi >= 60:
        sentences.append(_pick(_FORM_HOME_GOOD, home=home_team, home_form=round(hfi, 1)))
    elif hfi <= 40:
        sentences.append(_pick(_FORM_HOME_BAD, home=home_team, home_form=round(hfi, 1)))

    if afi >= 60:
        sentences.append(_pick(_FORM_AWAY_GOOD, away=away_team, away_form=round(afi, 1)))
    elif afi <= 40:
        sentences.append(_pick(_FORM_AWAY_BAD, away=away_team, away_form=round(afi, 1)))

    # 3. Diferencial ofensivo
    if abs(lam_h - lam_a) > 0.20:
        if lam_h >= lam_a:
            sentences.append(_pick(_STAT_ATTACK, home=home_team, away=away_team, lam_home=lam_h, lam_away=lam_a))
        else:
            sentences.append(_pick(_STAT_ATTACK_AWAY, home=home_team, away=away_team, lam_home=lam_h, lam_away=lam_a))

    # 4. Contexto H2H y necesidad
    if h2h_desc:
        if context.get("h2h_bonus_home", 0) > 0:
            sentences.append(_pick(_H2H_HOME, home=home_team, h2h_desc=h2h_desc))
        elif context.get("h2h_bonus_away", 0) > 0:
            sentences.append(_pick(_H2H_AWAY, away=away_team, h2h_desc=h2h_desc))
        else:
            sentences.append(_pick(_H2H_NEUTRAL, h2h_desc=h2h_desc))

    if home_need == "debe_ganar":
        sentences.append(_pick(_NEED_HOME_MUST, home=home_team))
    elif home_need in ("clasificado", "puede_perder"):
        sentences.append(_pick(_NEED_HOME_SAFE, home=home_team, away=away_team))

    if away_need == "debe_ganar":
        sentences.append(_pick(_NEED_AWAY_MUST, away=away_team))

    if is_knockout:
        sentences.append(_pick(_KNOCKOUT_NOTE))

    # 5. Mercados secundarios (solo si son interesantes)
    if over >= 0.55:
        sentences.append(_pick(_OVER_NOTE, over_pct=_pct(over)))
    elif over <= 0.40:
        sentences.append(_pick(_UNDER_NOTE, over_pct=_pct(over)))

    if bts >= 0.55:
        sentences.append(_pick(_BTS_NOTE, bts_pct=_pct(bts)))

    # 6. Confianza del modelo
    if conf >= 0.80:
        sentences.append(_pick(_CONFIDENCE_HIGH, conf_pct=_pct(conf)))
    elif conf >= 0.65:
        sentences.append(_pick(_CONFIDENCE_MED, conf_pct=_pct(conf)))
    else:
        sentences.append(_pick(_CONFIDENCE_LOW, conf_pct=_pct(conf)))

    # 7. Conclusión
    if diff < 8:
        sentences.append(_pick(_CONCLUSION_BALANCED))
    else:
        favorite = home_team if hw >= aw else away_team
        sentences.append(_pick(_CONCLUSION_FAVORITE, favorite=favorite))

    # Limitar a 6 oraciones para mantener el texto compacto
    final_sentences = sentences[:6]
    narrative = " ".join(final_sentences)

    logger.debug("[Narrative] %d sentences generated for %s vs %s", len(final_sentences), home_team, away_team)

    return narrative
