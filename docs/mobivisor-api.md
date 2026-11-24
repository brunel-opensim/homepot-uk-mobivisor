# MobiVisor integration guide

This guide describes the boundary between the UK application and Dealdio's
MobiVisor deployment. For the minimised demonstrator, only
`GET /devices/{deviceId}` is in scope; the action routes below are deferred.
Use it alongside the [architecture](architecture.md) and
[roadmap](roadmap.md) when implementing an endpoint.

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

    subgraph TERMINAL["Restaurant Windows POS terminal"]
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
    style TERMINAL fill:#f8fafc,stroke:#64748b
    style API fill:#2b697d,stroke:#2b697d,color:#ffffff
    style MDM fill:#2e6754,stroke:#2e6754,color:#ffffff
```

## JSON endpoints

- `GET /api/terminals` returns the normalized inventory for every terminal in the
  configured (or `?site=<slug>`) site.
- `GET /api/terminals/{terminal}` returns the normalized inventory for one
  terminal. Terminal names in the dashboard link to this endpoint.

## How a device lookup works

1. The Windows agent enrols with MobiVisor and reports inventory and status
   to the MobiVisor backend. The agent's enrolment, local transport and
   WebSocket connection are part of the MobiVisor deployment.
2. The UK dashboard calls the UK application. The application resolves the
   configured site and MobiVisor device ID from PostgreSQL and asks its
   provider adapter for the terminal's inventory.
3. In live mode, the adapter will call the MobiVisor management API with a
   service token. It will validate and map the response to `Inventory`.
   The application records the observation in PostgreSQL and returns the
   result through the dashboard or `GET /api/terminals`.

The current provider is synthetic. Its sample keys are internal fixtures.
The Windows agent's status and acknowledgement payloads describe traffic
from the agent to MobiVisor. They are a separate contract from responses
returned by the management API.

## Documented management API

| Provider route | Purpose in this project |
| --- | --- |
| `GET /devices/{deviceId}` | First live endpoint. Look up one enrolled Windows POS terminal by its management API ID. |
| `GET /devices` | Future inventory discovery. Confirm list envelope, pagination and filters with Dealdio before using it. |
| `PUT /devices/{deviceId}/actions` | Candidate for a later manual action. Confirm the route, action vocabulary, payload and returned correlation identifier for Device Info before implementation. |
| `GET /devicescommands/{device_command_id}` | Candidate for reading a correlated result. Confirm access, response fields and how an agent acknowledgement appears here. |

Use the deployment's HTTPS base URL and send `Authorization: Bearer <JWT>`
from the server-side adapter. The vendor guide describes an exported service
token as a Base64 container with `token` and `url` entries. Use the JWT within
that container as the bearer credential. Configure the approved URL and the
JWT server-side, with read scope for the first lookup. Keep the JWT, real
device IDs and raw deployment payloads out of the browser, Git and CI logs.

## Implement the first endpoint

- Reuse `DeviceProvider` and `Inventory` in
  [provider.py](../src/homepot/mobivisor/provider.py). Keep HTTP transport
  and wire mapping behind that interface. Resolve the target from the
  application's existing database mapping and use the stored provider ID as a
  single encoded URL path segment. Apply a bounded HTTP timeout.
- Use a sanitised successful response from Dealdio as the fixture. Confirm
  the response envelope, management device ID, Windows OS field and agent
  version field. Treat the management ID and the agent UDID as separate
  identifiers until their relationship is verified. Keep the restaurant site
  in PostgreSQL.
- Map a confirmed device report timestamp to an aware datetime. Keep
  `device_reported_at` absent when its meaning is unverified. The application
  records the fetch time as `observed_at`. A successful fetch is evidence of
  API availability. It does not establish terminal connectivity or POS
  application health. The Phase 2 specification describes monitor telemetry
  triggered through the Monitor tab, so confirm what updates the management
  API timestamp with that tab closed.
- Preserve the existing application error contract. A confirmed missing
  terminal maps to `DeviceMissing`, a timeout or unavailable provider to
  `ProviderUnavailable`, and invalid JSON, a mismatched device identity or
  an invalid payload to `InvalidResponse`. Treat access errors as provider
  failures and keep diagnostic details on the server. Failed lookups must
  leave observation history intact.
- Keep synthetic mode for local development and CI. Test response mapping,
  missing fields, missing devices, timeouts and malformed responses with
  mocked transport. Verify the normalised result through the existing
  PostgreSQL integration tests. Verify live behaviour from the UK server
  once the scoped credential and test terminal are available.

## Later action integration

Device Info is the proposed first manual operation. The Phase 2 specification
describes an on-demand agent command and a result acknowledgement. Before
wiring it up, confirm how the UK API submits it, obtains a command ID and
reads the terminal's outcome. Distinguish provider acceptance, agent
acknowledgement and any independently observed device state. The September
master report documents historical cases where policy delivery failed or a
received acknowledgement did not update the portal. If there is no confirmed
outcome, display **Outcome unconfirmed**.

## Source material

- *MobiVisor API Documentation*, pages 3–4 and the device and device-command routes.
- *Homepot Windows Agent Phase 2*, sections 4–7, on enrolment, transport, acknowledgements and monitoring.
- *MobiVisor Windows Agent Master Technical Report*, sections A and B, on policy delivery and command status.
