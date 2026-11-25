# UK demonstrator implementation roadmap

The goal of the minimised demonstrator is to read enrolled Windows POS device inventory from Dealdio's MobiVisor management API through a small UK integration API and dashboard. HOMEPOT Client remains the independent agent-based implementation of the same UK use case. See the [architecture](architecture.md) and [integration guide](mobivisor-api.md).

## Progress at a glance

| Milestone | Status | Evidence or dependency |
| --- | --- | --- |
| Repository and CI | Complete | [PR #1](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/1) established Python 3.12 and shared repository checks. |
| Architecture and release conventions | Complete | [Architecture](architecture.md) and [contributor guide](../CONTRIBUTING.md) are on main. |
| Initial PostgreSQL schema | Complete | [Database guide](../db/README.md) and migration checks on PostgreSQL 16. |
| Read-only prototype | Complete | [PR #6](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/6) added the synthetic lookup, dashboard and PostgreSQL tests; [PR #7](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/7) added the typed provider interface. |
| MobiVisor HTTP adapter | Complete locally | [PR #18](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/18) added the live adapter; [PR #22](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/22) added the sanitised fixture. Live verification from the UK server is pending. |
| Multi-device dashboard | Complete | [PR #19](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/19) added multiple devices and the site-level JSON endpoint. |
| Device history | Complete | [PR #23](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/23) added per-device history pages and JSON. |
| Discovery and local add/remove | Complete locally | [PR #25](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/25) added discovery; add/remove followed in PR #28–30, with `monitored` filtering in PR #40–41. |
| Management update timestamp | Complete | [PR #24](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/24) surfaced `last_management_update` from `updatedAt`. |
| Operator login | Complete | [PR #61](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/61) added the login-only page, signed sessions and CSRF tokens. |
| Device terminology | Complete | [PR #65](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/65) renamed the public UI, routes and JSON fields from terminal to device, with legacy aliases. |
| Read-only deployment | Pending | Needs authorised lookup from the UK server. |

Update this table when a milestone changes state. Link the implementation PR and
test evidence, and record the open dependency for blocked work.

## 1. Local prototype (complete)

- One Python application with modules for routes, server-rendered pages and the
  provider adapter. Demo and live site mappings are seeded or added through the
  local app.
- `/dashboard` and `GET /api/devices` show the monitored devices for a site, with
  OS, agent version, source and timestamps. `/discover` lists devices reported
  by MobiVisor and lets an operator add or remove them from the dashboard.
- `/devices/{name}/history` and `GET /api/devices/{name}/history` show
  stored observations. `GET /api/devices/{name}` returns one device's
  inventory, and `GET /api/discover` returns the device list as JSON.
- Operator login is required for all routes. Users are added manually with
  `tools/add_user.py`; passwords are stored as PBKDF2 hashes and sessions use
  a signed cookie plus CSRF-protected forms.
- CI covers a successful lookup, a missing device, an unavailable provider,
  invalid responses and an unknown device report time. Coverage for the newer
  discovery, add/remove and history routes is still being added.

## 2. Connect to the MobiVisor API

The HTTP adapter is implemented behind `DeviceProvider`. Transport, field
mapping and error mapping stay in that adapter so the UI and database remain
independent of the provider payload. Requests use a bounded timeout, and
synthetic mode remains the default for local development and CI.

| Confirm with Dealdio | Use in the implementation |
| --- | --- |
| Sanitised response from `GET /devices/{deviceId}` for an enrolled Windows device | Verified against the sanitised fixture and mocked transport tests. |
| Management API ID stability across a reboot or reconnect | Verify the persisted mapping separately from agent UDID persistence. |
| Timestamp meaning, update trigger and behaviour with the Monitor tab closed | `updatedAt` is shown as `last_management_update`; confirm whether any timestamp supports a last check-in label. |
| Available read-only service token scope and access from the UK server | Keep credentials in runtime configuration and verify the authorised lookup from the deployment host. |
| `GET /devices` list envelope and pagination | The current adapter expects a JSON array and no pagination; confirm before relying on discovery for large inventories. |

Keep credentials in runtime configuration and out of Git and CI output. This
milestone is complete locally when the adapter maps the sanitised response to
`Inventory` and the integration tests pass; it is blocked on live verification
from the UK server.

## 3. Verify from the UK server

- Deploy the dashboard and API to the existing UK server as one small service.
  Apply the migration, verify PostgreSQL access and run a read-only smoke check.
- **Complete when** the UK server can look up the enrolled test device with
  read-only access, persist its observation and show it to an operator.

## Known limitations before deployment

- Add/remove routes still accept caller-supplied values from an authenticated
  operator; keep the service on loopback unless HTTPS is configured.
- Device IDs are displayed in the local Discover page for mapping.
- Malformed POST bodies and some provider error statuses still return imprecise
  HTTP errors. Fix these before exposing the API beyond loopback.

## Deferred work

Not needed for the minimised read-only demonstrator:

- **One verified device action** — Device Info is the proposed first action.
  It needs a confirmed submission route, action vocabulary, correlation ID and
  result contract. An audited action path and outcome records would follow.
- **AI-assisted status and action proposals** — depends on the read-only flow
  and a verified manual action, plus evidence and approval gates.
- **Deployment hardening** — site scoping, rollback documentation and
  TimescaleDB/retention decisions were previously proposed. Add them only if
  the demonstration environment requires them.

## Storage and delivery decisions

PostgreSQL owns restaurant and device mappings and records observations in an
indexed table. `devices.monitored` controls which mapped devices appear on the
dashboard; removing a device keeps its history. Keep synthetic fixtures in CI
and use the dedicated Windows device only for authorised verification. Keep
credentials and raw provider responses out of issue or PR evidence.
