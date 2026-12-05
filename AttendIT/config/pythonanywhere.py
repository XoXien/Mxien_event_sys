"""Production settings for the PythonAnywhere WSGI app and management commands."""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

environment_file = Path(
    os.environ.get("DJANGO_ENV_FILE") or Path.home() / "attendit_data" / ".env"
).expanduser()
if not environment_file.is_file():
    raise ImproperlyConfigured(
        "Run python prepare_pythonanywhere.py --domain YOUR_SITE_HOSTNAME first."
    )
os.environ["DJANGO_ENV_FILE"] = str(environment_file)
# This profile never enables debug, even if an older local .env contains DEBUG=1.
os.environ["DJANGO_DEBUG"] = "0"

from .settings import *  # noqa: E402,F403

DEBUG = False
if not ALLOWED_HOSTS or any(host == "*" or host.startswith(".") for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured("Set exact site hostnames in DJANGO_ALLOWED_HOSTS.")
if len(SECRET_KEY) < 50 or SECRET_KEY.startswith("django-insecure-"):
    raise ImproperlyConfigured("Set a private, randomly generated deployment signing key.")
if PASSWORD_RESET_EMAIL_CONTEXT.get("protocol") != "https" or not PASSWORD_RESET_EMAIL_CONTEXT.get("domain"):
    raise ImproperlyConfigured("Set PASSWORD_RESET_ORIGIN to your HTTPS site origin.")
if not Path(DATABASES["default"]["NAME"]).is_file():
    raise ImproperlyConfigured("The deployment database is missing. Run the setup helper before migrating.")

CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in ALLOWED_HOSTS]
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
# A short initial HSTS lifetime avoids committing a newly configured domain for a year.
# Preload is deliberately off; no browser preload-list enrollment is implied.
SECURE_HSTS_SECONDS = 3600
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False
# PythonAnywhere supplies the WSGI HTTPS scheme; do not trust client-supplied proxy headers.
SECURE_PROXY_SSL_HEADER = None
DATABASES["default"]["OPTIONS"] = {"timeout": 20}
