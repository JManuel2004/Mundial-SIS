"""
Paquete de fuentes de datos en vivo para el motor de análisis.

Reemplaza la dependencia de football-data.org (que en plan gratuito solo expone
la competición activa) por APIs JSON públicas:

  - sofascore_source : partidos recientes + H2H
  - fifa_source      : ranking FIFA oficial (con fallback estático)

Filosofía: peticiones bien formadas con un User-Agent honesto, ritmo respetuoso,
1 request por dominio a la vez, caché agresiva y fallo graceful. Sin rotación de
identidades ni evasión de controles anti-bot.
"""
