# UK MobiVisor demonstrator

The HOMEPOT UK food and restaurant use case has two independently deployed implementations. HOMEPOT Client uses its own dashboard, backend and endpoint agent. This repository provides a minimal operator dashboard and integration API for reading Windows POS device inventory through MobiVisor.

The Korean taxi demonstrator provides the reference pattern: its platform sends a device request through an MDM Integration Hub, which maps the device ID, calls MobiVisor and returns the outcome. The UK Integration API plays that role for restaurant operators.

**Current implementation:** The read-only lookup path and local device mapping
controls exist. The app resolves the monitored devices for a configured site,
calls either the synthetic provider or the MobiVisor HTTP adapter, records an
observation, and renders a dashboard with per-device history and JSON
endpoints. The Discover page lists devices from MobiVisor's `GET /devices` and
lets an operator add or remove them from the local dashboard. Operator login is
now required for every route. Live API access still needs verification from the
UK server; MobiVisor action submission and AI features are deferred in the
[roadmap](roadmap.md).

## Read-only lookup (current scope)

```mermaid
sequenceDiagram
    participant UI as UK operator dashboard
    participant API as UK Integration API
    participant DB as PostgreSQL
    participant MDM as MobiVisor management API
    UI->>API: Request device lookup
    API->>DB: Resolve site and monitored provider device IDs
    API->>MDM: GET /devices/{deviceId}
    MDM-->>API: Inventory response
    API->>DB: Record observation
    API-->>UI: Show device, source and timestamps
```

| Component | Current responsibility |
| --- | --- |
| UK operator dashboard | Show monitored devices for a site in a compact table, with links to per-device history and JSON views. Provide a Discover page to add or remove devices. |
| UK Integration API | Resolve mapped device IDs, call the provider adapter, record observations and expose JSON endpoints. |
| PostgreSQL | Store site/device mappings, the `monitored` flag and observation history. |
| MobiVisor | Provide enrolled Windows device inventory through its management API. |

### Routes

| Route | Responsibility |
| --- | --- |
| `GET /login`, `POST /login` | Operator login-only page and credential check. |
| `POST /logout` | Clear the signed session cookie. |
| `GET /dashboard` | Dashboard of monitored devices for the configured site. |
| `GET /` | Redirects authenticated users to `/dashboard`. |
| `GET /discover` | MobiVisor device list with Add/Mapped actions. |
| `GET /devices/{name}/history` | HTML observation history for one device. |
| `GET /api/devices` | JSON inventory for all monitored devices. |
| `GET /api/devices/{name}` | JSON inventory for one device. |
| `GET /api/devices/{name}/history` | JSON observation history for one device. |
| `GET /api/discover` | JSON device list with a `mapped` flag. |
| `POST /devices` | Add or re-enable a device on the configured site. |
| `POST /devices/remove` | Set `monitored = false`; history is preserved. |

The former `/terminals/{terminal}` page redirects to
`/devices/{name}/history`. The former `/api/terminals` routes remain as
aliases, but return the `name` field instead of `terminal`.

Add and remove change only the local `devices.monitored` column. They do not
call MobiVisor. Operators are provisioned manually and sign in with email and
password; the resulting HMAC-signed cookie and a per-form CSRF token protect
all dashboard, discovery, history and JSON routes. Keep the service on loopback
unless HTTPS is configured.

The app records `observed_at` (UK API fetch time) separately from
`device_reported_at` (a provider-supplied device report time, when confirmed)
and `last_management_update` (the management API's `updatedAt` value). A
successful fetch proves API availability, not device connectivity or POS
application health.

## First demonstrator milestone

Use one restaurant site and the enrolled Windows POS devices configured for it.

1. Keep the read-only lookup working with the synthetic provider in local development and CI.
2. Confirm the live base URL, scoped read-only token and sanitised response with Dealdio.
3. The HTTP adapter behind `DeviceProvider` is implemented; verify the lookup from the UK server once the scoped credential is available.

The [integration guide](mobivisor-api.md) defines the provider boundary and the
remaining contract questions. The
[roadmap](roadmap.md) records implementation status.

## Deferred design

MobiVisor action submission, outcome recording and further site scoping are not
part of the minimised deployment. The sequence
below is a future target, contingent on Dealdio confirming a supported action
and result contract. Local add/remove of devices is not a MobiVisor action.

```mermaid
sequenceDiagram
    participant UI as UK operator dashboard
    participant API as UK Integration API
    participant MDM as MobiVisor
    participant POS as Windows POS device
    UI->>API: Request a supported action
    API->>API: Authorise operator and resolve device ID
    API->>MDM: Submit action
    MDM-->>API: Return submission status
    API-->>UI: Show pending action
    MDM->>POS: Deliver action
    POS-->>MDM: Report outcome
    MDM-->>API: Make outcome available
    API-->>UI: Show confirmed outcome
```

AI-assisted status explanations and approval-gated action proposals are also
deferred; they depend on the read-only flow and a verified manual action. See
[HOMEPOT Client's validation envelope](https://github.com/brunel-opensim/homepot-client/blob/main/docs/ai-validation-gates.md)
and [approval-gated delegation](https://github.com/brunel-opensim/homepot-client/blob/main/docs/ai-delegation-plan.md)
for reference patterns when that work starts.
