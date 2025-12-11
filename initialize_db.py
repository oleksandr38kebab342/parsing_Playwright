#!/usr/bin/env python
"""Ініціалізація БД: запуск міграцій та підготовка таблиць."""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "parser_app.settings")

import django
from django.core.management import call_command

django.setup()

print("🔄 Running migrations...")
try:
    # Ensure app migrations are created
    call_command("makemigrations", "parser_app", verbosity=1)
    call_command("migrate", verbosity=1)
    print("✅ Migrations completed successfully!")
except Exception as e:
    print(f"❌ Migration error: {e}")
    sys.exit(1)

print("✨ Database initialized and ready!")
