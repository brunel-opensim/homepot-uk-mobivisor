# UK demonstrator implementation roadmap

The goal of the minimised demonstrator is to read enrolled Windows POS terminal inventory from Dealdio's MobiVisor management API through a small UK integration API and dashboard. HOMEPOT Client remains the independent agent-based implementation of the same UK use case. See the [architecture](architecture.md) and [integration guide](mobivisor-api.md).

## Progress at a glance

| Milestone | Status | Evidence or dependency |
| --- | --- | --- |
| Repository and CI | Complete | [PR #1](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/1) established Python 3.12 and shared repository checks. |
| Architecture and release conventions | Complete | [Architecture](architecture.md) and [contributor guide](../CONTRIBUTING.md) are on main. |
| Initial PostgreSQL schema | Complete | [Database guide](../db/README.md) and migration checks on PostgreSQL 16. |
| Read-only prototype | Complete | [PR #6](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/6) added the synthetic lookup, dashboard and PostgreSQL tests. [PR #7](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/7) added the typed provider interface and adapter tests. |
| MobiVisor API access | In progress | HTTP adapter and mocked transport tests are implemented. Live verification still needs the UK server, scoped token and enrolled terminal. |
| Read-only deployment | Pending | Needs authorised lookup from the UK server. |

Update this table when a milestone changes state. Link the implementation PR and
test evidence, and record the open dependency for blocked work.

## 1. Read-only prototype (complete)

- One Python application with modules for routes, server-rendered pages and the
  provider adapter. One synthetic restaurant and one Windows POS terminal are
  seeded in PostgreSQL.
- `GET /api/terminal` and `/` show the mapped site, terminal, OS, agent version,
  source and timestamps. Failed lookups leave observation history intact.
- CI covers a successful lookup, a missing terminal, an unavailable provider,
  invalid responses and unknown device report time.

## 2. Connect to the MobiVisor API

| Confirm with Dealdio | Use in the implementation |
| --- | --- |
| Sanitised response from `GET /devices/{deviceId}` for an enrolled Windows terminal | Verify response structure, Windows fields and fixture mapping. |
| Management API ID stability across a reboot or reconnect | Verify the persisted mapping separately from agent UDID persistence. |
| Timestamp meaning, update trigger and behaviour with the Monitor tab closed | Determine whether a timestamp supports a last check-in label. |
| Available read-only service token scope and access from the UK server | Keep credentials in runtime configuration and verify the authorised lookup from the deployment host. |

- Add one HTTP adapter behind `DeviceProvider`. Keep transport, field mapping
  and error mapping in that adapter so the UI and database stay independent of
  the provider payload. Use a bounded timeout.
- Keep synthetic mode for local development and CI. Add a sanitised fixture and
  mocked transport tests for the success, missing, timeout and malformed cases.
- Keep credentials in runtime configuration and out of Git and CI output.
- **Complete when** the adapter maps a confirmed sanitised response to
  `Inventory`, and the existing integration tests pass with it.

## 3. Verify from the UK server

- Deploy the dashboard and API to the existing UK server as one small service.
  Apply the migration, verify PostgreSQL access and run a read-only smoke check.
- **Complete when** the UK server can look up the enrolled test terminal with
  read-only access, persist its observation and show it to an operator.

## Deferred work

Not needed for the minimised read-only demonstrator:

- **One verified device action** — Device Info is the proposed first action.
  It needs a confirmed submission route, action vocabulary, correlation ID and
  result contract. An audited action path and outcome records would follow.
- **AI-assisted status and action proposals** — depends on the read-only flow
  and a verified manual action, plus evidence and approval gates.
- **Deployment hardening** — operator authentication, site scoping, rollback
  documentation and TimescaleDB/retention decisions were previously proposed.
  Add them only if the demonstration environment requires them.

## Storage and delivery decisions

PostgreSQL owns restaurant and terminal mappings and records observations in an
indexed table. Keep synthetic fixtures in CI and use the dedicated Windows
terminal only for authorised verification. Keep device identifiers, credentials
and raw provider responses out of issue or PR evidence.
