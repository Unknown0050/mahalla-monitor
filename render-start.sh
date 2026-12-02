#!/usr/bin/env bash
# Render: ishga tushirish (Start Command: bash render-start.sh)
# Bepul tarifda disk vaqtinchalik: server har uyg'onganda fayllar qurilgan holatiga qaytadi. Demo rejimida
# baza qurish bosqichida tayyorlangan, bu yerda faqat sanalar bugunga suriladi (bir soniyadan kam).
set -o errexit
if [ "${DEMO_REJIM:-0}" = "1" ]; then
  python manage.py demo_tayyorla --tez
else
  python manage.py migrate --noinput
fi
# Bepul tarifda protsessor ulushi kichik — bitta jarayon va 4 ta oqim yetarli (ikkinchi jarayon faqat
# ishga tushishni sekinlashtiradi va xotira oladi).
exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-10000}" \
  --workers "${WEB_CONCURRENCY:-1}" --threads 4 --timeout 120 \
  --access-logfile -
