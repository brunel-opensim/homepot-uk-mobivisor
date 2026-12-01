# homepot-uk-mobivisor

Standalone MobiVisor dashboard and integration API for the HOMEPOT UK food and restaurant demonstrator.

- [Architecture and first demonstrator milestone](docs/architecture.md)
- [MobiVisor integration guide](docs/mobivisor-api.md)
- [Implementation roadmap](docs/roadmap.md)
- [Contributing and local CI checks](CONTRIBUTING.md)

## Current status

This repository is a local operator dashboard and integration API. It reads
enrolled Windows POS devices for a configured site from either a synthetic
provider or the MobiVisor HTTP adapter, records each successful lookup in
PostgreSQL, and renders a dashboard, per-device history and JSON endpoints.
The Discover page lists devices reported by MobiVisor and lets an operator add
or remove them from the local dashboard. Live lookups from the UK server are
still pending Dealdio authorisation.

Operator login is required for every page and JSON endpoint. Accounts are added
manually through `tools/add_user.py`; there is no registration or password
reset. MobiVisor action submission is deferred in the
[roadmap](docs/roadmap.md). Add/remove only changes the local
`devices.monitored` flag — it does not change MobiVisor.

## Quick start

For a fresh local database and demo run:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
# Edit .env: set HOMEPOT_SESSION_SECRET (openssl rand -hex 32)
# and, for live data, HOMEPOT_MOBIVISOR_BASE_URL / HOMEPOT_MOBIVISOR_TOKEN
set -a && . ./.env && set +a
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/migrations/001_initial.sql
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/migrations/002_last_management_update.sql
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/migrations/003_users.sql
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/migrations/004_environment_and_model.sql
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/seed/demo.sql
sh scripts/with_project_db.sh python tools/add_user.py operator@example.com
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/tests/initial_schema.sql
sh scripts/with_project_db.sh python -m homepot.mobivisor.app
```

Then open http://127.0.0.1:8000/login. The wrapper keeps this project's PostgreSQL
role/database isolated from HOMEPOT Client or other local backends.

## Install and run locally

Install dependencies with `python -m pip install -r requirements.txt` in a
Python 3.12 virtual environment. That file installs this package in editable
mode with the pinned development tools; runtime and dev dependencies are
declared in `pyproject.toml`.

This project uses a dedicated `homepot_mobivisor` database and
`homepot_mobivisor_user` role. Prefix database commands with
`scripts/with_project_db.sh` so settings from HOMEPOT Client or other local
PostgreSQL work cannot leak in. From the repository root:

```sh
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/migrations/001_initial.sql
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/migrations/002_last_management_update.sql
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/migrations/003_users.sql
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/migrations/004_environment_and_model.sql
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/seed/demo.sql
sh scripts/with_project_db.sh python tools/add_user.py operator@example.com
export HOMEPOT_SESSION_SECRET="$(openssl rand -hex 32)"
sh scripts/with_project_db.sh python -m homepot.mobivisor.app
```

The user helper prompts for a password without echoing it and stores only a
PBKDF2 hash. Use `--update` to change an existing operator's password. The
session secret signs login cookies; keep it in the local `.env` and restart the
app if it changes.

Open http://127.0.0.1:8000/login to sign in, then use
http://127.0.0.1:8000/dashboard for the dashboard,
http://127.0.0.1:8000/discover for device discovery, or
http://127.0.0.1:8000/api/devices for JSON. The dashboard shows only
monitored devices. Device names link to an HTML history page at
`/devices/{name}/history`; the adjacent `(JSON)` link opens
`/api/devices/{name}`. Each successful lookup records an observation.

Without live credentials the app runs in synthetic mode. Setting both
`HOMEPOT_MOBIVISOR_BASE_URL` and `HOMEPOT_MOBIVISOR_TOKEN` enables the live
adapter and device discovery.

## Pages and endpoints

| Route | Purpose |
| --- | --- |
| `GET /login`, `POST /login` | Operator login page and credential check. |
| `POST /logout` | Clear the signed session cookie. |
| `GET /dashboard` | Dashboard for the configured site: monitored devices only. |
| `GET /` | Redirects authenticated users to `/dashboard`. |
| `GET /discover` | Devices reported by MobiVisor, with Add/Mapped actions. Needs live config. |
| `GET /devices/{name}/history` | Observation history for one device. |
| `GET /api/devices` | JSON inventory for all monitored devices. |
| `GET /api/devices/{name}` | JSON inventory for one device. |
| `GET /api/devices/{name}/history` | JSON observation history for one device. |
| `GET /api/discover` | JSON device list from MobiVisor with a `mapped` flag. |
| `POST /devices` | Add or re-enable a device on the configured site. |
| `POST /devices/remove` | Stop monitoring a device; its history is kept. |

The former `/terminals/{terminal}` page redirects to
`/devices/{name}/history`. The former `/api/terminals` routes remain as
aliases, but return the `name` field instead of `terminal`.

All routes except `/login` require a valid signed session. HTML pages redirect
to `/login` when the session is missing; JSON endpoints return `401`. All forms
carry a CSRF token tied to that session, including Add, Remove and Log out. Keep
the app on loopback until HTTPS is configured; session cookies are `HttpOnly`
and `SameSite=Lax`, with `Secure` added automatically for HTTPS requests.

## Run the tests

After the database setup above, apply the schema smoke test and run the suite:

```sh
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/tests/initial_schema.sql
sh scripts/with_project_db.sh python -m unittest discover -s tests
```

The tests are integration tests: they write observations to this project's
database and compare against stored rows. Use a fresh database and do not run
them in parallel against the same one. See the
[contributor guide](CONTRIBUTING.md#run-integration-tests-locally) for the full
local check sequence.

## Configuration

The application reads settings from the environment only; a `.env` file is a
local convenience and must be sourced into the shell before starting the app.
Copy the values from `.env.example` into your shell environment or export them
directly.

| Variable | Default | Purpose |
| --- | --- | --- |
| `HOMEPOT_SITE_SLUG` | `demo-restaurant` | Site slug seeded in `db/seed/demo.sql`. |
| `HOMEPOT_HOST` | `127.0.0.1` | Loopback listener host. |
| `HOMEPOT_PORT` | `8000` | Listener port. |
| `HOMEPOT_LOG_DIR` | `logs` | Directory for the rotating log file. |
| `HOMEPOT_MOBIVISOR_BASE_URL` | unset | Optional MobiVisor management API base URL. With a token, enables the live adapter and discovery. |
| `HOMEPOT_MOBIVISOR_TOKEN` | unset | Optional bearer JWT for the live adapter. Keep this server-side. |
| `HOMEPOT_MOBIVISOR_INSECURE_TLS` | `false` | Disable TLS certificate verification for the live adapter. Local demo only; the MobiVisor test certificate expired on 2026-12-01. |
| `HOMEPOT_PROVIDER_TIMEOUT` | `10` | Timeout in seconds for live provider requests. |
| `HOMEPOT_SESSION_SECRET` | required | At least 32 random characters used to sign login cookies. |
| `HOMEPOT_SESSION_MAX_AGE` | `28800` | Login lifetime in seconds (default 8 hours). |

The wrapper pins `PGUSER` and `PGDATABASE` to this project and clears inherited
`PG*` settings. Override them with `HOMEPOT_MOBIVISOR_PGUSER`,
`HOMEPOT_MOBIVISOR_PGDATABASE`, `HOMEPOT_MOBIVISOR_PGHOST`,
`HOMEPOT_MOBIVISOR_PGPORT` and `HOMEPOT_MOBIVISOR_PGPASSWORD` if needed.
Changing the site requires a matching row in the database. The synthetic
provider only answers the configured demo device ID; discovery needs live
credentials.

## Logging

The app logs to the console and to a rotating `logs/app.log` (up to three
backups). Set `HOMEPOT_LOG_DIR` to move the file. Records cover startup
settings, each request and its status, successful observations with source and
timestamps, and lookup, provider and database failures. Credentials and raw
provider payloads are not logged. Log files are gitignored; `logs/.gitkeep`
keeps the directory in the repository.

## Reading the dashboard

- `Lookup time (UTC)` is `observed_at` in JSON: when the UK API fetched the
  data. It is not currently shown in the HTML tables.
- `Last check-in` is `device_reported_at` in JSON. It is not currently shown
  in the HTML tables because no provider report timestamp is verified; the
  stub does not supply one.
- `Last management update` is `last_management_update`: the management API's
  `updatedAt` value when supplied, otherwise **Unknown**. It is a provider
  timestamp, not evidence of device connectivity. It is stored with each
  observation and appears in the per-device history and JSON.
- Only monitored devices are listed. Removing one keeps its database row and
  history; it can be re-added from Discover.
- A recent lookup time alone does not prove device connectivity or POS
  application health. See the [database guide](db/README.md) and
  [architecture](docs/architecture.md) for the distinction.
