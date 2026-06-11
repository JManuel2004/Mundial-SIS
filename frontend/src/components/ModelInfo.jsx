/**
 * ModelInfo — sección colapsable "¿Cómo funciona el modelo?".
 *
 * Explica al usuario las bases del motor Dixon-Coles de forma accesible.
 */

import { useState } from 'react'

const STEPS = [
  {
    icon: '📐',
    title: 'Modelo Dixon-Coles',
    desc: 'Extensión del modelo de Poisson que corrige la subestimación de resultados con pocos goles (0-0, 1-0, 0-1, 1-1) mediante un parámetro de correlación ρ = -0.13.',
  },
  {
    icon: '📈',
    title: 'Forma ponderada',
    desc: 'El rendimiento reciente de cada equipo se calcula con decaimiento exponencial (×0.75 por partido antiguo) y ponderación por importancia de la competición: World Cup = 1.0, amistosos = 0.5.',
  },
  {
    icon: '🎯',
    title: 'Índice contextual',
    desc: 'Las probabilidades se ajustan según la necesidad de resultado de cada equipo (¿debe ganar?, ¿ya clasificado?), el dominio histórico en el H2H y la fase del torneo.',
  },
  {
    icon: '🔒',
    title: 'Confianza del análisis',
    desc: 'La fiabilidad se calcula a partir de la cantidad de partidos, recencia de los datos, disponibilidad de H2H y calidad de las competiciones. Máximo: 95%.',
  },
  {
    icon: '📊',
    title: 'Calibración Brier Score',
    desc: 'Cada predicción se almacena y se evalúa con el Brier Score una vez terminado el partido. BS < 0.20 indica un modelo bien calibrado.',
  },
]

export default function ModelInfo() {
  const [open, setOpen] = useState(false)

  return (
    <div className="bg-navy-800 border border-gray-800 rounded-xl overflow-hidden">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-5 py-3.5 hover:bg-navy-700 transition-colors"
      >
        <div className="flex items-center gap-2">
          <span className="text-blue-400 text-sm font-bold">⚙</span>
          <span className="text-gray-300 text-sm font-medium">¿Cómo funciona el modelo?</span>
          <span className="bg-navy-700 border border-gray-700 text-gray-500 text-xs px-1.5 py-0.5 rounded font-mono">
            Motor Estadístico v1.0
          </span>
        </div>
        <svg
          viewBox="0 0 24 24"
          className={`w-4 h-4 text-gray-500 fill-current transition-transform duration-200 ${open ? 'rotate-180' : ''}`}
        >
          <path d="M7 10l5 5 5-5z" />
        </svg>
      </button>

      {open && (
        <div className="px-5 pb-5 border-t border-gray-800 animate-fade-in">
          <div className="pt-4 space-y-4">
            {STEPS.map((step) => (
              <div key={step.title} className="flex gap-3">
                <span className="text-xl shrink-0 mt-0.5">{step.icon}</span>
                <div>
                  <p className="text-gray-200 text-sm font-semibold mb-0.5">{step.title}</p>
                  <p className="text-gray-500 text-xs leading-relaxed">{step.desc}</p>
                </div>
              </div>
            ))}
          </div>
          <p className="text-gray-700 text-xs mt-5 border-t border-gray-800 pt-3">
            Solo con fines informativos. El fútbol es impredecible — ningún modelo garantiza resultados.
          </p>
        </div>
      )}
    </div>
  )
}
