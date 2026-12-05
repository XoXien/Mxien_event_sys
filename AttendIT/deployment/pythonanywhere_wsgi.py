"""Paste this file into the WSGI configuration linked on PythonAnywhere's Web tab.

The setup helper rewrites the two paths below to match your actual installation.
"""
import os
import sys
from pathlib import Path

project_home = Path.home() / "AttendIT_v0.39"
environment_file = Path.home() / "attendit_data" / ".env"
if str(project_home) not in sys.path:
    sys.path.insert(0, str(project_home))
os.environ["DJANGO_ENV_FILE"] = str(environment_file)
os.environ["DJANGO_SETTINGS_MODULE"] = "config.pythonanywhere"

from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()
