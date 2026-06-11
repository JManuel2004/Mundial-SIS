#!/bin/bash
set -e

echo "🌍 Iniciando Sistema de Análisis Mundial 2026..."

# Verificar que existe .env
if [ ! -f backend/.env ]; then
    echo "❌ Error: No existe backend/.env"
    echo "   Copia backend/.env.example a backend/.env y configura tu API key"
    exit 1
fi

# Backend
echo "🔧 Instalando dependencias del backend..."
cd backend
pip install -r requirements.txt -q
echo "🚀 Iniciando backend en puerto 8000..."
uvicorn main:app --reload --port 8000 &
BACKEND_PID=$!
cd ..

# Frontend
echo "📦 Instalando dependencias del frontend..."
cd frontend
npm install --silent
echo "🎨 Iniciando frontend en puerto 5173..."
npm run dev &
FRONTEND_PID=$!
cd ..

echo ""
echo "✅ Sistema listo!"
echo "   Frontend: http://localhost:5173"
echo "   Backend:  http://localhost:8000"
echo "   API Docs: http://localhost:8000/docs"
echo ""
echo "Presiona Ctrl+C para detener todo"

# Esperar y limpiar al salir
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo 'Sistema detenido.'" EXIT
wait
