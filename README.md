# homepot-uk-mobivisor

Standalone MobiVisor dashboard and integration API for the HOMEPOT UK food and restaurant demonstrator.

- [Architecture and first demonstrator milestone](docs/architecture.md)
- [Implementation roadmap](docs/roadmap.md)
- [Contributing and local CI checks](CONTRIBUTING.md)

## Current status

This repository is a read-only local prototype. It looks up one seeded demo
terminal, renders a dashboard and JSON endpoint, and records each successful
lookup in PostgreSQL. Operator authentication, site scoping, action submission,
live MobiVisor credentials and AI-assisted features are design targets tracked
in the [roadmap](docs/roadmap.md), not implemented behaviour. The roadmap's
progress table is the source of truth for what is complete.

## Install and run the local read-only prototype

Install dependencies with `python -m pip install -r requirements.txt` in a
Python 3.12 virtual environment. That file installs this package in editable
mode with the pinned development tools; runtime and dev dependencies are
declared in `pyproject.toml`.

Point the standard PostgreSQL connection settings (`PGHOST`, `PGPORT`,
`PGUSER`, `PGDATABASE` and authentication) at a fresh development database,
then run from the repository root.

```sh
psql -X -v ON_ERROR_STOP=1 -f db/migrations/001_initial.sql
psql -X -v ON_ERROR_STOP=1 -f db/seed/demo.sql
python -m homepot_uk_mobivisor.app
```

Open http://127.0.0.1:8000/ for the dashboard or
http://127.0.0.1:8000/api/terminal for JSON. Each successful lookup records a
synthetic observation. The prototype listens on loopback for local development
and uses a stub provider without live credentials.

## Configuration

The prototype reads its settings from the environment. Copy the values from
`.env.example` into your shell environment or export them directly.

| Variable | Default | Purpose |
| --- | --- | --- |
| `HOMEPOT_SITE_SLUG` | `demo-restaurant` | Site slug seeded in `db/seed/demo.sql`. |
| `HOMEPOT_PROVIDER_DEVICE_ID` | `demo-pos-1` | MobiVisor device ID seeded for that site. |
| `HOMEPOT_HOST` | `127.0.0.1` | Loopback listener host. |
| `HOMEPOT_PORT` | `8000` | Listener port. |

PostgreSQL uses the standard libpq `PG*` variables; no separate database URL is
required. Changing the site or device settings requires a matching row in the
database, and the stub provider only answers the configured demo device ID.

When other projects on the same machine use PostgreSQL, prefix local database
commands with `sh scripts/with-project-db.sh`. It pins this project's `PGUSER`
and `PGDATABASE` and clears inherited `PG*` settings; see the
[contributor guide](CONTRIBUTING.md#run-integration-tests-locally).

## Reading the dashboard

- `Lookup time (UTC)` is `observed_at`: when the UK API fetched the data.
- `Last check-in` is `device_reported_at`: a provider-supplied device report
  time. The stub does not supply one, so the dashboard shows **Unknown**.
- A recent lookup time alone does not prove device connectivity or POS
  application health. See the [database guide](db/README.md) and
  [architecture](docs/architecture.md) for the distinction.
