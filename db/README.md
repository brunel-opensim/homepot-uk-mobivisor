# Database

Use PostgreSQL for sites, terminals and historical device observations. Each
terminal belongs to a site and maps to one MobiVisor device ID within the
demonstrator's configured MobiVisor deployment.

The integration API supplies `observed_at` as the time it fetched the data.
Set `device_reported_at` only when the provider supplies a timestamp confirmed
to represent a device report. Leave it null when the report time is unknown.
The two times serve different purposes in the dashboard and AI evidence checks.
`last_management_update` records the management API's `updatedAt` value when
supplied. It is a provider timestamp, not evidence of device connectivity.

## Verify the migrations

Create a fresh PostgreSQL database, then run these commands from the repo root
using a connection configured through the standard PostgreSQL client settings.

```sh
psql -X -v ON_ERROR_STOP=1 -f db/migrations/001_initial.sql
psql -X -v ON_ERROR_STOP=1 -f db/migrations/002_last_management_update.sql
psql -X -v ON_ERROR_STOP=1 -f db/tests/initial_schema.sql
```

CI runs these files against PostgreSQL 16. The migrations apply in order; the
second one is safe to re-run. The smoke test rolls back its synthetic records.

Observations start in a regular PostgreSQL table. Consider a TimescaleDB
hypertable when the available sampling cadence and history requirements are
known. Keep command and approval records in relational tables when that
workflow is introduced.
