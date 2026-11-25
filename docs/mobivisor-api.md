# MobiVisor integration guide

This guide describes the boundary between the UK application and Dealdio's
MobiVisor deployment. The read-only device endpoints are in scope; the action
routes below are deferred. Use it alongside the [architecture](architecture.md) and
[roadmap](roadmap.md).

```mermaid
flowchart TB
    subgraph UK["UK server environment"]
        UI["UK operator dashboard"]
        API["UK Integration API"]
        DB[("PostgreSQL")]
        UI -->|"Device lookup and action requests"| API
        API -.->|"Inventory, status and outcomes"| UI
        API <-->|"Site mappings and device observations"| DB
    end

    subgraph DEALDIO["Dealdio MDM deployment"]
        MDM["MobiVisor management API"]
    end

    subgraph DEVICE["Restaurant Windows POS device"]
        AGENT["MobiVisor Windows agent"]
        POS["POS application"]
    end

    ORDERS["Restaurant order and transaction systems"]

    API -->|"HTTPS device lookup and planned actions"| MDM
    MDM -.->|"Device data and command results"| API
    MDM -->|"Policies and device commands"| AGENT
    AGENT -.->|"Inventory, status and acknowledgements"| MDM
    POS <-->|"Orders and transactions"| ORDERS

    style UK fill:#f2f6fb,stroke:#31547e,stroke-dasharray:5 4
    style DEALDIO fill:#eef7f2,stroke:#326754
    style DEVICE fill:#f8fafc,stroke:#64748b
    style API fill:#2b697d,stroke:#2b697d,color:#ffffff
    style MDM fill:#2e6754,stroke:#2e6754,color:#ffffff
```

## JSON endpoints

- `GET /api/devices` returns the normalized inventory for every monitored
  device in the configured (or `?site=<slug>`) site.
- `GET /api/devices/{name}` returns the normalized inventory for one
  device. The dashboard's `(JSON)` link opens this endpoint.
- `GET /api/devices/{name}/history` returns stored observations for one
  device, newest first and limited to 20 records. Each record includes the
  fetch time, device report time, management update time, OS, agent version and
  source.

The former `/api/terminals` routes remain as aliases and return the same
payloads with the identity field named `name`.
- `GET /api/discover` returns devices from MobiVisor with a `mapped` flag
  showing whether each is currently monitored on the dashboard.
- `GET /discover` renders the same list as an HTML page with Add/Mapped actions.
  Discovery requires live credentials; in synthetic mode it shows no devices.

## How a device lookup works

1. The Windows agent enrols with MobiVisor and reports inventory and status
   to the MobiVisor backend. The agent's enrolment, local transport and
   WebSocket connection are part of the MobiVisor deployment.
2. The UK dashboard calls the UK application. The application resolves the
   configured site and MobiVisor device ID for each monitored device from
   PostgreSQL and asks its provider adapter for that device's inventory.
3. In live mode, the adapter calls the MobiVisor management API with a service
   token, validates and maps the response to `Inventory`, and the application
   records the observation in PostgreSQL. The result is returned through the
   dashboard, `/devices/{name}/history` or `GET /api/devices`.

The synthetic provider is used in local development and CI. Its sample keys are
internal fixtures. The Windows agent's status and acknowledgement payloads
describe traffic from the agent to MobiVisor. They are a separate contract from
responses returned by the management API.

## Documented management API

| Provider route | Purpose in this project |
| --- | --- |
| `GET /devices/{deviceId}` | Implemented. Look up one enrolled Windows POS device by its management API ID. |
| `GET /devices` | Implemented for discovery. The adapter expects a JSON array and does not handle pagination; confirm filtering behaviour with Dealdio. |
| `PUT /devices/{deviceId}/actions` | Candidate for a later manual action. Confirm the route, action vocabulary, payload and returned correlation identifier for Device Info before implementation. |
| `GET /devicescommands/{device_command_id}` | Candidate for reading a correlated result. Confirm access, response fields and how an agent acknowledgement appears here. |

Use the deployment's HTTPS base URL and send `Authorization: Bearer <JWT>`
from the server-side adapter. The vendor guide describes an exported service
token as a Base64 container with `token` and `url` entries. Use the JWT within
that container as the bearer credential. Configure the approved URL and the
JWT server-side, with read scope for lookups. Keep the JWT, raw deployment
payloads and CI output server-side; device IDs are shown in the local UI for
mapping but should stay out of issue and PR evidence.

## Provider adapter and mapping

- `DeviceProvider` and `Inventory` live in
  [provider.py](../src/homepot/mobivisor/provider.py). HTTP transport and wire
  mapping stay behind that interface. The target is resolved from the
  application's database mapping and the stored provider ID is used as a
  single encoded URL path segment. Requests use a bounded HTTP timeout.
- A sanitised successful response from Dealdio is kept as a fixture. The
  adapter validates the response envelope, management device ID, Windows OS
  field and agent version field. `status.kernel_version` maps to
  `operating_system`, and `status.bor_secure_version_name` maps to
  `agent_version`. The management ID and agent UDID are treated as separate
  identifiers until their relationship is verified. The restaurant site stays
  in PostgreSQL.
- `updatedAt` maps to `last_management_update`. A confirmed device report
  timestamp would map to an aware `device_reported_at`; until its meaning is
  verified, that field stays unset and the dashboard shows **Unknown**. The
  application records the fetch time as `observed_at`. A successful fetch is
  evidence of API availability. It does not establish device connectivity or
  POS application health. The Phase 2 specification describes monitor telemetry
  triggered through the Monitor tab, so confirm what updates the management
  API timestamp with that tab closed.
- The error contract is: a confirmed missing device maps to `DeviceMissing`,
  a timeout or unavailable provider to `ProviderUnavailable`, and invalid JSON,
  a mismatched device identity or an invalid payload to `InvalidResponse`.
  Treat access errors as provider failures and keep diagnostic details on the
  server. Failed lookups leave observation history intact.
- Synthetic mode remains the default for local development and CI. Response
  mapping, missing fields, missing devices, timeouts and malformed responses
  are tested with mocked transport, and the normalised result is verified
  through the PostgreSQL integration tests. Live behaviour still needs
  verification from the UK server once the scoped credential and test device
  are available.

## Later action integration

Device Info is the proposed first manual operation. The Phase 2 specification
describes an on-demand agent command and a result acknowledgement. Before
wiring it up, confirm how the UK API submits it, obtains a command ID and
reads the device's outcome. Distinguish provider acceptance, agent
acknowledgement and any independently observed device state. The September
master report documents historical cases where policy delivery failed or a
received acknowledgement did not update the portal. If there is no confirmed
outcome, display **Outcome unconfirmed**.

## Source material

- *MobiVisor API Documentation*, pages 3–4 and the device and device-command routes.
- *Homepot Windows Agent Phase 2*, sections 4–7, on enrolment, transport, acknowledgements and monitoring.
- *MobiVisor Windows Agent Master Technical Report*, sections A and B, on policy delivery and command status.
