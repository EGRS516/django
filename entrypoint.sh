#!/bin/bash

# Esperar a que la base de datos esté lista (opcional, docker-compose healthcheck ya lo hace)
echo "Aplicando migraciones..."
python manage.py migrate --noinput

echo "Recolectando archivos estáticos..."
python manage.py collectstatic --noinput

# Si se pasan argumentos al contenedor, ejecutarlos en lugar de iniciar Gunicorn
if [ $# -gt 0 ]; then
    echo "Ejecutando comando personalizado: $@"
    exec "$@"
fi

echo "Iniciando Gunicorn..."
exec gunicorn ecommerce.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 3 \
    --access-logfile - \
    --error-logfile -
