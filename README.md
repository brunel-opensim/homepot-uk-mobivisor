# homepot-uk-mobivisor

Standalone MobiVisor dashboard and integration API for the HOMEPOT UK food and restaurant demonstrator.

- [Architecture and first demonstrator milestone](docs/architecture.md)
- [Implementation roadmap](docs/roadmap.md)
- [Contributing and local CI checks](CONTRIBUTING.md)

## Run the local read-only prototype

Install dependencies with `python -m pip install -r requirements.txt` in a
Python 3.12 virtual environment. Point the standard PostgreSQL connection
settings (`PGHOST`, `PGPORT`, `PGUSER`, `PGDATABASE` and authentication) at
a fresh development database, then run from the repository root.

```sh
psql -X -v ON_ERROR_STOP=1 -f db/migrations/001_initial.sql
psql -X -v ON_ERROR_STOP=1 -f db/seed/demo.sql
PYTHONPATH=src python -m homepot_uk_mobivisor.app
```

Open http://127.0.0.1:8000/ for the dashboard or
http://127.0.0.1:8000/api/terminal for JSON. Each successful lookup records a
synthetic observation. The prototype listens on loopback for local development
and uses a stub provider without live credentials.
