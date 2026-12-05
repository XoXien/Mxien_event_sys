"""Prepare persistent data and a WSGI file without replacing an existing database.

Run inside your PythonAnywhere virtualenv after installing requirements.txt:
    python prepare_pythonanywhere.py --domain YOURNAME.pythonanywhere.com
"""
import argparse
import os
from pathlib import Path
import re
import secrets
import shlex
import shutil
import sqlite3
import tempfile

from dotenv import dotenv_values, set_key

PROJECT = Path(__file__).resolve().parent


def validate_database(path):
    """Reject an empty or unrelated SQLite file instead of starting a new account database."""
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"auth_user", "events_event", "attendance_attendance"}.issubset(tables):
            raise ValueError("The database has no AttendIT tables. It was not overwritten; supply your existing AttendIT database.")
        if connection.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Database integrity check failed; no existing data was replaced.")


def copy_database_if_missing(source, target):
    """Use SQLite's backup API for a consistent first copy; never overwrite live data."""
    if target.exists():
        if not target.is_file():
            raise ValueError("The destination database path is not a file.")
        validate_database(target)
        return False
    if not source.is_file():
        raise ValueError("Source database not found. Supply your current db.sqlite3 with --source-db.")
    validate_database(source)
    handle, temporary = tempfile.mkstemp(prefix=".database-", dir=target.parent)
    os.close(handle)
    temporary = Path(temporary)
    try:
        with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as original:
            with sqlite3.connect(temporary) as backup:
                original.backup(backup)
                if backup.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise ValueError("Database integrity check failed; the destination was not changed.")
        # An exclusive link protects a database created by another setup process.
        try:
            os.link(temporary, target)
        except FileExistsError:
            return False
    finally:
        temporary.unlink(missing_ok=True)
    return True


def copy_missing_media(source, target):
    """Existing deployed uploads take precedence over files in a newer ZIP."""
    copied = 0
    if not source.is_dir():
        return copied
    for original in source.rglob("*"):
        if not original.is_file() or original.is_symlink():
            continue
        destination = target / original.relative_to(source)
        if destination.exists():
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        handle, name = tempfile.mkstemp(prefix=".upload-", dir=destination.parent)
        os.close(handle)
        temporary = Path(name)
        try:
            shutil.copyfile(original, temporary)
            temporary.chmod(0o644)
            try:
                os.link(temporary, destination)
                copied += 1
            except FileExistsError:
                pass
        finally:
            temporary.unlink(missing_ok=True)
    return copied


def save_environment(path, values):
    """Write private configuration atomically without printing any secret values."""
    handle, name = tempfile.mkstemp(prefix=".settings-", dir=path.parent)
    os.close(handle)
    temporary = Path(name)
    try:
        temporary.write_text("# AttendIT production configuration; keep this file private.\n")
        for key, value in sorted(values.items()):
            set_key(str(temporary), key, str(value), quote_mode="always")
        if not path.exists() or path.read_bytes() != temporary.read_bytes():
            os.replace(temporary, path)
        path.chmod(0o600)
    finally:
        temporary.unlink(missing_ok=True)


def prepare(domain, data_directory, source_database, source_media):
    data = data_directory.expanduser().resolve()
    if data == PROJECT or PROJECT in data.parents:
        raise ValueError("Choose a data directory outside the versioned project folder.")
    data.mkdir(parents=True, exist_ok=True)
    database = data / "db.sqlite3"
    created = copy_database_if_missing(source_database.expanduser().resolve(), database)
    media, static = data / "media", data / "staticfiles"
    media.mkdir(exist_ok=True)
    static.mkdir(exist_ok=True)
    uploads = copy_missing_media(source_media.expanduser().resolve(), media)
    environment = data / ".env"
    local_values = dotenv_values(PROJECT / ".env", interpolate=False)
    # Import the existing mail configuration, then retain any deployed settings.
    values = {key: value for key, value in local_values.items()
              if value is not None and (key.startswith("EMAIL_") or key == "DEFAULT_FROM_EMAIL")}
    values.update({key: value for key, value in dotenv_values(environment, interpolate=False).items() if value is not None})
    if not values.get("DJANGO_SECRET_KEY"):
        values["DJANGO_SECRET_KEY"] = secrets.token_urlsafe(64)
    values.update({
        "DJANGO_DEBUG": "0", "DJANGO_ALLOWED_HOSTS": domain,
        "PASSWORD_RESET_ORIGIN": "https://" + domain,
        "DJANGO_DB_PATH": str(database), "DJANGO_MEDIA_ROOT": str(media),
        "DJANGO_STATIC_ROOT": str(static),
    })
    save_environment(environment, values)
    wsgi = PROJECT / "deployment" / "pythonanywhere_wsgi.py"
    wsgi.parent.mkdir(exist_ok=True)
    wsgi.write_text(
        "# Paste this entire file into the WSGI file linked on the Web tab.\n"
        "import os\nimport sys\n\n"
        f"project_home = {str(PROJECT)!r}\n"
        "if project_home not in sys.path:\n    sys.path.insert(0, project_home)\n"
        f"os.environ['DJANGO_ENV_FILE'] = {str(environment)!r}\n"
        "os.environ['DJANGO_SETTINGS_MODULE'] = 'config.pythonanywhere'\n\n"
        "from django.core.wsgi import get_wsgi_application\napplication = get_wsgi_application()\n"
    )
    print("Copied the existing database." if created else "Kept the deployed database unchanged.")
    print(f"Copied {uploads} missing media file(s); existing uploads were kept.")
    print(f"Private settings: {environment}")
    print(f"Web source and working directory: {PROJECT}")
    print(f"Paste this WSGI file into the Web-tab WSGI editor: {wsgi}")
    print(f"Static mapping: /static/ -> {static}")
    print(f"Media mapping: /media/ -> {media}")
    print("Enable Force HTTPS on the Web tab, then reload your web app.")
    print("Run these commands in this project folder before reloading:")
    prefix = f"DJANGO_ENV_FILE={shlex.quote(str(environment))} "
    for command in ["migrate --noinput", "collectstatic --noinput", "check --deploy"]:
        print(prefix + "python manage.py " + command + " --settings=config.pythonanywhere")
    return {"database": database, "environment": environment, "media": media, "static": static, "wsgi": wsgi}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain", required=True, help="Host only, e.g. YOURNAME.pythonanywhere.com or YOURNAME.eu.pythonanywhere.com")
    parser.add_argument("--data-dir", type=Path, default=Path.home() / "attendit_data")
    parser.add_argument("--source-db", type=Path, default=PROJECT / "db.sqlite3")
    parser.add_argument("--source-media", type=Path, default=PROJECT / "media")
    args = parser.parse_args()
    domain = args.domain.strip().lower()
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if len(domain) > 253 or not re.fullmatch(rf"{label}(?:\.{label})+", domain):
        parser.error("Use only your website hostname, without https://, a path, or a port.")
    try:
        prepare(domain, args.data_dir, args.source_db, args.source_media)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Setup could not finish: {error}\n")


if __name__ == "__main__":
    main()
