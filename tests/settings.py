"""Test settings: the parser app on an in-memory SQLite database."""

SECRET_KEY = "tests-only"
INSTALLED_APPS = ["parser_app"]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
