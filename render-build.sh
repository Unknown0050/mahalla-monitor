#!/usr/bin/env bash
# Render: qurish bosqichi (Build Command: bash render-build.sh)
set -o errexit
pip install --upgrade pip
pip install -r requirements.txt
python manage.py collectstatic --noinput
if [ "${DEMO_REJIM:-0}" = "1" ]; then
  # Demo baza shu yerda (qurish mashinasi kuchliroq) quriladi va tayyor obrazga kiradi:
  # server uyg'onganda uni qaytadan qurish shart emas — faqat sanalar bugunga suriladi.
  rm -f db.sqlite3 demo_sana.txt
  python manage.py demo_tayyorla
fi
