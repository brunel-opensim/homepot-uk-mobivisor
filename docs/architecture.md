# UK MobiVisor demonstrator

The HOMEPOT UK food and restaurant use case has two independently deployed implementations. HOMEPOT Client uses its own dashboard, backend and endpoint agent. This repository provides a minimal operator dashboard and integration API for reading Windows POS terminal inventory through MobiVisor.

The Korean taxi demonstrator provides the reference pattern: its platform sends a device request through an MDM Integration Hub, which maps the device ID, calls MobiVisor and returns the outcome. The UK Integration API plays that role for restaurant operators.

**Current implementation:** The read-only lookup path exists. It resolves the seeded terminals for a configured site, calls either the synthetic provider or the MobiVisor HTTP adapter, and records an observation. Live API access still needs verification from the UK server using the contract items in the [integration guide](mobivisor-api.md). Action submission, operator authentication and AI features are deferred in the [roadmap](roadmap.md).

## Read-only lookup (current scope)

```mermaid
sequenceDiagram
    participant UI as UK operator dashboard
    participant API as UK Integration API
    participant DB as PostgreSQL
    participant MDM as MobiVisor management API
    UI->>API: Request terminal lookup
    API->>DB: Resolve site and provider device ID
    API->>MDM: GET /devices/{deviceId}
    MDM-->>API: Inventory response
    API->>DB: Record observation
    API-->>UI: Show terminal, source and timestamps
```

| Component | Current responsibility |
| --- | --- |
| UK operator dashboard | Show all terminals for a site in a compact table, with terminal names linking to their JSON view. |
| UK Integration API | Resolve the mapped device ID, call the provider adapter and record the observation. |
| PostgreSQL | Store site/device mappings and observation history. |
| MobiVisor | Provide enrolled Windows terminal inventory through its management API. |

The app records `observed_at` (UK API fetch time) separately from
`device_reported_at` (a provider-supplied device report time, when confirmed).
A successful fetch proves API availability, not terminal connectivity or POS
application health.

## First demonstrator milestone

Use one restaurant site and one enrolled Windows POS terminal.

1. Keep the read-only lookup working with the synthetic provider in local development and CI.
2. Confirm the live base URL, scoped read-only token and sanitised response with Dealdio.
3. Replace the stub with one HTTP adapter behind `DeviceProvider`, then verify the lookup from the UK server.

The [integration guide](mobivisor-api.md) defines the current boundary and the
exact contract questions.

## Deferred design

Action submission, outcome recording, operator authentication and site scoping
are not part of the minimised deployment. The sequence below is a future target,
contingent on Dealdio confirming a supported action and result contract.

```mermaid
sequenceDiagram
    participant UI as UK operator dashboard
    participant API as UK Integration API
    participant MDM as MobiVisor
    participant POS as Windows POS terminal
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
