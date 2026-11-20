# Contributing

Create a feature branch from `main` and open a pull request for review.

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
python scripts/check.py
```

The command validates workflows with actionlint and checks Python formatting with
Black, linting with Flake8, import order with isort, and types with mypy.
GitHub Actions runs the same command on pull requests and pushes to `main`,
then runs the PostgreSQL and application tests.

## Run integration tests locally

From the repository root, point the standard PostgreSQL connection settings
at a fresh, dedicated test database. The application tests write observation
records to that database. They are integration tests rather than isolated unit
tests: they share database state and compare against previously stored rows,
so use a fresh database and do not run them in parallel against the same one.

```sh
psql -X -v ON_ERROR_STOP=1 -f db/migrations/001_initial.sql
psql -X -v ON_ERROR_STOP=1 -f db/tests/initial_schema.sql
psql -X -v ON_ERROR_STOP=1 -f db/seed/demo.sql
python -m unittest discover -s tests
```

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
