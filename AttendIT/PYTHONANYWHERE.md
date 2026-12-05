# Deploy AttendIT on PythonAnywhere

This package is prepared for Django, SQLite, and PythonAnywhere's WSGI hosting. The existing database and accounts are included. The setup helper keeps deployed data outside versioned code folders so later releases can reuse it.

## 1. Upload the project

Upload `AttendIT_v0.39.zip` through PythonAnywhere's Files tab. If your computer has newer attendance records than the included database, upload your current `db.sqlite3` and `media/` into the extracted project before running setup.

Open a Bash console and run:

```bash
cd ~
unzip AttendIT_v0.39.zip
cd AttendIT_v0.39
mkvirtualenv attendit-venv --python=python3.12
python -m pip install --no-cache-dir -r requirements.txt
```

Python 3.12 must be offered by your account's system image and selected for the Web app too. Python 3.10 or 3.13 can also run the project; substitute the same available version in both places. For an existing virtualenv, activate it with `workon attendit-venv` instead of recreating it. Upload the source code rather than a Windows virtualenv.

## 2. Prepare your domain and persistent database

Replace `YOURNAME.pythonanywhere.com` with the exact hostname shown on your Web tab. EU accounts may use `YOURNAME.eu.pythonanywhere.com`. Enter the host without `https://` or a trailing slash.

```bash
python prepare_pythonanywhere.py --domain YOURNAME.pythonanywhere.com
python manage.py migrate --noinput --settings=config.pythonanywhere
python manage.py collectstatic --noinput --settings=config.pythonanywhere
python manage.py check --deploy --settings=config.pythonanywhere
```

The helper creates these locations under your actual home directory:

| Location | Purpose |
|---|---|
| `~/attendit_data/db.sqlite3` | Existing accounts, events, attendance and stamps |
| `~/attendit_data/media/` | Uploaded student photos and event images |
| `~/attendit_data/staticfiles/` | Collected CSS, scripts, logos and Django admin assets |
| `~/attendit_data/.env` | Private production settings and a retained signing key |

On the first setup, the database is copied with SQLite's backup API. Later runs keep the deployed database and existing uploads. No `createsuperuser` command is needed for the included database. A new private signing key is created once for deployment and retained on subsequent runs; existing account passwords remain valid.

The production profile disables debug, enables secure cookies and HTTPS redirects, and fixes password-reset links to your HTTPS hostname. HSTS preload is deliberately disabled: `check --deploy` may report **security.W021** about preload. This is the expected optional warning; investigate any other warning or error.

If you are moving an already hosted installation into the persistent folder for the first time, point the helper to its latest data:

```bash
python prepare_pythonanywhere.py --domain YOURNAME.pythonanywhere.com --source-db /home/YOURNAME/OLD_PROJECT/db.sqlite3 --source-media /home/YOURNAME/OLD_PROJECT/media
```

Once `~/attendit_data/db.sqlite3` exists, the helper retains it even if a different source database is supplied. It does not silently replace live data.

## 3. Configure the Web app

On PythonAnywhere's Web tab, add a web app using **Manual configuration** and the same Python version as your virtualenv.

| Web setting | Value |
|---|---|
| Source code | `/home/YOURNAME/AttendIT_v0.39` |
| Working directory | `/home/YOURNAME/AttendIT_v0.39` |
| Virtualenv | `/home/YOURNAME/.virtualenvs/attendit-venv` |

The setup helper prints the actual paths for your installation. Use those if your project folder or home directory is different.

Open `deployment/pythonanywhere_wsgi.py` in your project. After setup, its paths are filled in for you. Copy its entire contents into the **WSGI configuration file linked on the Web tab**, replacing that file's sample code. Editing only `config/wsgi.py` does not configure the PythonAnywhere Web app.

## 4. Map static files and uploads

Add both entries in the Web tab's **Static files** section:

| URL | Directory |
|---|---|
| `/static/` | `/home/YOURNAME/attendit_data/staticfiles` |
| `/media/` | `/home/YOURNAME/attendit_data/media` |

Map only these two public folders. Do not map the project root or the `attendit_data` parent, which contains your private database and environment file.

Enable **Force HTTPS** in the Web tab's Security section, then click **Reload**. For a custom domain, configure its HTTPS certificate first.

## 5. Open and check the site

Open `https://YOURNAME.pythonanywhere.com/` and check:

- The landing page, student login, organizer login, logos and styles load.
- Your existing administrator can sign in at `/bsiteventsysadmin/`.
- Student photos and event images load through `/media/`.
- A phone can open the organizer scanner over HTTPS and grant camera permission.
- Front/back switching works; the front preview is mirrored and the back preview is normal.
- Scanning opens identity confirmation, and attendance is saved only after Confirm.

Use PythonAnywhere's Reload button after code or environment changes. The hosted site runs through WSGI; do not use `manage.py runserver` for this deployment.

## Gmail password-reset email

The helper imports the project's current email configuration on first setup and retains the deployed values on later runs. Edit `~/attendit_data/.env` to configure the sender:

```dotenv
EMAIL_HOST='smtp.gmail.com'
EMAIL_PORT='587'
EMAIL_USE_TLS='1'
EMAIL_HOST_USER='your-sender@gmail.com'
EMAIL_HOST_PASSWORD='your-google-app-password'
```

Use a Google App Password for that sender. Keep the generated signing key and database paths in this private file. Reload the Web app after editing it.

In the active virtualenv and project folder, run:

```bash
python manage.py check_reset_email --settings=config.pythonanywhere
```

This checks SMTP authentication without sending a message. Host plan restrictions can affect outbound mail; the actual PythonAnywhere connection must be verified there. Password-reset links use the HTTPS domain supplied to the setup helper. Do not use localhost as their origin.

## Future ZIP upgrades

Back up the deployed database and media before migrations. Extract the new release into a new code folder, activate your virtualenv, install its requirements, and run its setup helper with the same domain. Then run `migrate`, `collectstatic`, and `check --deploy` with `--settings=config.pythonanywhere`. Update the Web source/working directory and paste the new generated WSGI file, then reload.

Keep `~/attendit_data/` in place. Its database, uploads and signing key are reused, and the two Web static mappings stay the same. For an alternative `--data-dir`, use the exact `DJANGO_ENV_FILE=...` commands printed by the helper and its generated WSGI file.

Event timing still updates when the site is used. A background `update_event_timing` command is optional; scheduled-task availability depends on the account plan.

## Troubleshooting

| Symptom | Check |
|---|---|
| HTTP 400 / DisallowedHost | Run setup with the exact Web-tab hostname and reload. |
| HTTP 500 / import error | Read the Web error log; check the selected virtualenv and install all requirements, including `zxcvbn`. |
| Production environment missing | Run the setup helper, then use `config.pythonanywhere` and its generated WSGI file. |
| Missing CSS, scripts or logos | Run `collectstatic` with production settings and verify `/static/` points to the printed directory. |
| Missing uploaded photos | Verify the `/media/` mapping and that the latest uploads were imported. |
| CSRF 403 | Use the configured HTTPS domain consistently and reload after changing it. |
| Phone camera unavailable | Open the HTTPS site, allow camera permission and check that the QR library can load from its CDN. |
| Existing administrator is missing | Check the database path printed by setup; import the correct existing database rather than making a new superuser. |

## Official references

- [Existing Django project deployment](https://help.pythonanywhere.com/pages/DeployExistingDjangoProject/)
- [Static files and uploaded media](https://help.pythonanywhere.com/pages/DjangoStaticFiles/)
- [Force HTTPS](https://help.pythonanywhere.com/pages/ForcingHTTPS/)
- [Available Python versions](https://help.pythonanywhere.com/pages/PythonVersions)
- [Django deployment checks](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)
- [PythonAnywhere scheduled tasks](https://help.pythonanywhere.com/pages/ScheduledTasks/)
