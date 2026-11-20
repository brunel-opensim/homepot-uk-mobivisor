#!/bin/sh
set -eu

unset PGHOST PGPORT PGPASSWORD PGSERVICE PGSERVICEFILE PGPASSFILE
export PGUSER="${HOMEPOT_MOBIVISOR_PGUSER:-homepot_mobivisor_user}"
export PGDATABASE="${HOMEPOT_MOBIVISOR_PGDATABASE:-homepot_mobivisor}"

if [ -n "${HOMEPOT_MOBIVISOR_PGHOST:-}" ]; then
    export PGHOST="$HOMEPOT_MOBIVISOR_PGHOST"
fi
if [ -n "${HOMEPOT_MOBIVISOR_PGPORT:-}" ]; then
    export PGPORT="$HOMEPOT_MOBIVISOR_PGPORT"
fi
if [ -n "${HOMEPOT_MOBIVISOR_PGPASSWORD:-}" ]; then
    export PGPASSWORD="$HOMEPOT_MOBIVISOR_PGPASSWORD"
fi

if [ "$#" -eq 0 ]; then
    echo "Usage: scripts/with-project-db.sh <command> [args...]" >&2
    exit 2
fi

exec "$@"
