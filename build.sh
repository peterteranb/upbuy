#!/usr/bin/env bash
# UP-59 · Lo corre Render en cada despliegue (buildCommand de render.yaml). No se usa en la PC.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input

# Datos de demo con sus fotos. El disco del plan gratis se borra en cada despliegue y al
# despertar, pero lo que se crea aquí queda dentro de la imagen publicada. Por eso se borran
# y se vuelven a crear (también se pierde lo que se haya hecho con las cuentas de demo).
# Con CARGAR_DEMO=0 no se tocan.
if [ "${CARGAR_DEMO:-0}" = "1" ]; then
  python manage.py cargar_demo --borrar
  python manage.py cargar_demo
fi
