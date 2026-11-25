# Contributing

Create a feature branch from `main` and open a pull request for review. Python
tooling lives in `tools/`; shell helpers live in `scripts/`. Use snake_case
filenames in both directories, for example `add_user.py` and
`with_project_db.sh`.

## Run checks before pushing

Use Python 3.12. Create and activate a virtual environment, then install the pinned dependencies.

```sh
python -m venv .venv
python -m pip install -r requirements.txt
```

Install actionlint 1.7.7 and put it on your PATH. With Go installed:

```sh
go install github.com/rhysd/actionlint/cmd/actionlint@v1.7.7
```

Ensure the Go binary directory (normally `go env GOPATH` followed by `/bin`) is on your PATH. Run:

```sh
python tools/check.py
```

The command validates workflows with actionlint and checks Python formatting with
Black, linting with Flake8, import order with isort, and types with mypy.
GitHub Actions runs the same command on pull requests and pushes to `main`,
then runs the PostgreSQL and application tests.

## Run integration tests locally

Use `scripts/with_project_db.sh` for database commands so this project never
inherits connection settings from HOMEPOT Client or other local work. The
wrapper pins `PGUSER` and `PGDATABASE` to the dedicated role and database for
this repository and clears other `PG*` variables.

From the repository root, apply the migration, schema smoke test and seed to
that database, then run the suite through the wrapper. The application tests
write observation records to that database. They are integration tests rather
than isolated unit tests: they share database state and compare against
previously stored rows, so use a fresh database and do not run them in
parallel against the same one.

```sh
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/migrations/001_initial.sql
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/migrations/002_last_management_update.sql
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/migrations/003_users.sql
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/tests/initial_schema.sql
sh scripts/with_project_db.sh psql -X -v ON_ERROR_STOP=1 -f db/seed/demo.sql
sh scripts/with_project_db.sh python -m unittest discover -s tests
```

The defaults are `homepot_mobivisor_user` and `homepot_mobivisor`. Override
them with `HOMEPOT_MOBIVISOR_PGUSER` and `HOMEPOT_MOBIVISOR_PGDATABASE` if your
local names differ; `HOMEPOT_MOBIVISOR_PGHOST`, `HOMEPOT_MOBIVISOR_PGPORT` and
`HOMEPOT_MOBIVISOR_PGPASSWORD` are available for non-local connections. Keep
the HOMEPOT Client database untouched.

## Release versioning

Use `pyproject.toml` as the source of the project version. Use
`MAJOR.MINOR.PATCH` numbers and prefix Git release tags with `v`.

While the demonstrator is in the `0.x` series, increase the minor version
for new capabilities or breaking changes to the integration API, and
increase the patch version for compatible fixes. Reset the patch number
when increasing the minor version.

The first release, `v0.1.0`, marks the first verified Windows POS
demonstration. Verify device lookup and one supported action through to
its confirmed outcome. For each release, review any version change in a
pull request, verify CI on the release commit on `main`, and tag that
commit. Record the tested version and any known limitations in the
release notes. Use the tag to identify the deployed build and the version
to restore if a rollout needs to be reversed.
