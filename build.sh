#!/usr/bin/env bash
# Render Build Script for MIZAN E-Commerce
set -o errexit

python -m pip install --upgrade pip
pip install -r requirements.txt

python manage.py collectstatic --noinput --clear
python manage.py migrate --noinput
python manage.py seed_mizan
