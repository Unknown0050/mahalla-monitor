"""Eski nom (moslik uchun): python manage.py telegram_bot  ==  python manage.py ishchi"""
from .ishchi import Command as IshchiCommand


class Command(IshchiCommand):
    help = "Eski nom — `python manage.py ishchi` bilan bir xil (bot + xabarlar navbati + rejali vazifalar)"
