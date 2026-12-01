#!/usr/bin/env bash
# Render: ishga tushirish (Start Command: bash render-start.sh)
# Bepul tarifda disk vaqtinchalik: server har uyg'onganda yoki qayta ishga tushganda fayllar (shu jumladan SQLite
# bazasi) tozalanadi. Demo rejimida shu yerda baza yaratilib, namunaviy ma'lumotlar qaytadan yuklanadi.
set -o errexit
if [ "${DEMO_REJIM:-0}" = "1" ]; then
  python manage.py demo_tayyorla
else
  python manage.py migrate --noinput
fi
exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-10000}" \
  --workers "${WEB_CONCURRENCY:-2}" --threads 2 --timeout 120 \
  --access-logfile -
