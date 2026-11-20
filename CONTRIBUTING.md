# Contributing

Create a feature branch from `main` and open a pull request for review.

## Run checks before pushing

Use Python 3.12. Create and activate a virtual environment, then install Ruff:

```sh
python -m venv .venv
python -m pip install -r requirements-dev.txt
```

Install actionlint 1.7.7 and put it on your PATH. With Go installed:

```sh
go install github.com/rhysd/actionlint/cmd/actionlint@v1.7.7
```

Ensure the Go binary directory (normally `go env GOPATH` followed by `/bin`) is on your PATH. Run:

```sh
python scripts/check.py
```

This checks GitHub Actions workflow syntax, Python linting, and Python formatting. GitHub Actions runs the same command on pull requests and pushes to `main`. Application tests can be added to the shared command when the application has code to test.
