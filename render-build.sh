#!/usr/bin/env bash
# Render: qurish bosqichi (Build Command: bash render-build.sh)
set -o errexit
pip install --upgrade pip
pip install -r requirements.txt
python manage.py collectstatic --noinput
