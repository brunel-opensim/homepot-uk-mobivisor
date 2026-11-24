# homepot-uk-mobivisor

Standalone MobiVisor dashboard and integration API for the HOMEPOT UK food and restaurant demonstrator.

- [Architecture and first demonstrator milestone](docs/architecture.md)
- [MobiVisor integration guide](docs/mobivisor-api.md)
- [Implementation roadmap](docs/roadmap.md)
- [Contributing and local CI checks](CONTRIBUTING.md)

## Current status

This repository is a read-only local prototype. It looks up one seeded demo
terminal, renders a dashboard and JSON endpoint, and records each successful
lookup in PostgreSQL. The minimised deployment goal is to replace the stub with
one MobiVisor API adapter and verify that lookup from the UK server. Operator
authentication, site scoping, actions and AI features are deferred in the
[roadmap](docs/roadmap.md), not implemented behaviour.

## Install and run the local read-only prototype

Install dependencies with `python -m pip install -r requirements.txt` in a
Python 3.12 virtual environment. That file installs this package in editable
mode with the pinned development tools; runtime and dev dependencies are
declared in `pyproject.toml`.

This project uses a dedicated `homepot_mobivisor` database and
`homepot_mobivisor_user` role. Prefix database commands with
`scripts/with-project-db.sh` so settings from HOMEPOT Client or other local
PostgreSQL work cannot leak in. From the repository root:

```sh
sh scripts/with-project-db.sh psql -X -v ON_ERROR_STOP=1 -f db/migrations/001_initial.sql
sh scripts/with-project-db.sh psql -X -v ON_ERROR_STOP=1 -f db/seed/demo.sql
sh scripts/with-project-db.sh python -m homepot.mobivisor.app
```

Open http://127.0.0.1:8000/ for the dashboard or
http://127.0.0.1:8000/api/terminals for JSON. Terminal names in the dashboard
link to their individual JSON view at `/api/terminals/{terminal}`. Each
successful lookup records a synthetic observation. The prototype listens on
loopback for local development and uses a stub provider without live credentials.

## Run the tests

After the database setup above, apply the schema smoke test and run the suite:

```sh
sh scripts/with-project-db.sh psql -X -v ON_ERROR_STOP=1 -f db/tests/initial_schema.sql
sh scripts/with-project-db.sh python -m unittest discover -s tests
```

The tests are integration tests: they write observations to this project's
database and compare against stored rows. Use a fresh database and do not run
them in parallel against the same one. See the
[contributor guide](CONTRIBUTING.md#run-integration-tests-locally) for the full
local check sequence.

## Configuration

The prototype reads its settings from the environment. Copy the values from
`.env.example` into your shell environment or export them directly.

| Variable | Default | Purpose |
| --- | --- | --- |
| `HOMEPOT_SITE_SLUG` | `demo-restaurant` | Site slug seeded in `db/seed/demo.sql`. |
| `HOMEPOT_HOST` | `127.0.0.1` | Loopback listener host. |
| `HOMEPOT_PORT` | `8000` | Listener port. |
| `HOMEPOT_LOG_DIR` | `logs` | Directory for the rotating log file. |
| `HOMEPOT_MOBIVISOR_BASE_URL` | unset | Optional MobiVisor management API base URL. When set with a token, the app uses the live adapter instead of the stub. |
| `HOMEPOT_MOBIVISOR_TOKEN` | unset | Optional bearer JWT for the live adapter. Keep this server-side. |
| `HOMEPOT_PROVIDER_TIMEOUT` | `10` | Timeout in seconds for live provider requests. |

The wrapper pins `PGUSER` and `PGDATABASE` to this project and clears inherited
`PG*` settings. Override them with `HOMEPOT_MOBIVISOR_PGUSER`,
`HOMEPOT_MOBIVISOR_PGDATABASE`, `HOMEPOT_MOBIVISOR_PGHOST`,
`HOMEPOT_MOBIVISOR_PGPORT` and `HOMEPOT_MOBIVISOR_PGPASSWORD` if needed.
Changing the site or device settings requires a matching row in the database,
and the stub provider only answers the configured demo device ID.

## Logging

The app logs to the console and to a rotating `logs/app.log` (up to three
backups). Set `HOMEPOT_LOG_DIR` to move the file. Records cover startup
settings, each request and its status, successful observations with source and
timestamps, and lookup, provider and database failures. Credentials and raw
provider payloads are not logged. Log files are gitignored; `logs/.gitkeep`
keeps the directory in the repository.

## Reading the dashboard

- `Lookup time (UTC)` is `observed_at`: when the UK API fetched the data.
- `Last check-in` is `device_reported_at`: a provider-supplied device report
  time. The stub does not supply one, so the dashboard shows **Unknown**.
- A recent lookup time alone does not prove device connectivity or POS
  application health. See the [database guide](db/README.md) and
  [architecture](docs/architecture.md) for the distinction.
