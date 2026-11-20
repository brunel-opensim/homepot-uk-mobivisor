# UK demonstrator implementation roadmap

The goal is a standalone operator dashboard and Python Integration API for managing enrolled Windows POS terminals through MobiVisor. HOMEPOT Client remains the independent agent-based implementation of the same UK use case. The Korean taxi demonstrator's MDM Integration Hub provides the integration pattern. Dealdio operates the MobiVisor deployment and has tested the Windows agent integration. See the [architecture](architecture.md) for component responsibilities and sequence diagrams.

## Progress at a glance

| Milestone | Status | Evidence or dependency |
| --- | --- | --- |
| Repository and CI | Complete | [PR #1](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/1) established Python 3.12 and shared repository checks. |
| Architecture and release conventions | Complete | [Architecture](architecture.md) and [contributor guide](../CONTRIBUTING.md) are on main. |
| Initial PostgreSQL schema | Complete | [Database guide](../db/README.md) and migration checks on PostgreSQL 16. |
| Read-only prototype | Complete | [PR #6](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/6) added the synthetic lookup, dashboard and PostgreSQL tests. [PR #7](https://github.com/brunel-opensim/homepot-uk-mobivisor/pull/7) added the typed provider interface and adapter tests. |
| Read-only deployment | Pending | Requires Dealdio’s sanitised device response and authorised read-only test access. |
| One verified device action | Pending | Requires confirmation of the supported action and result contract. |
| AI-assisted status and action proposals | Planned | Builds on recorded evidence and the verified manual workflow. |

Update this table when a milestone changes state. Link the implementation PR and test evidence, and record the open dependency for blocked work. Track the prototype and live verification independently.

## 1. Build the read-only prototype

- Use one Python application with modules for API routes, server-rendered pages, the MobiVisor adapter and device workflows. Add an AI module when its first feature lands.
- Seed one synthetic restaurant and one Windows POS terminal. Resolve the provider device ID from the PostgreSQL mapping. Show the mapped site, terminal name and available OS or agent information on one dashboard page and through one read-only API endpoint.
- Use a synthetic provider fixture until Dealdio supplies a representative response. Keep provider field mapping in the adapter so the UI and database remain independent of the response shape.
- Store the source and the UK API fetch time for each observation. Store device report time separately when its meaning is established. Display **Last check-in unknown** when it is absent. A recent fetch does not establish device connectivity or POS application health.
- Cover a successful lookup, a missing terminal, an unavailable provider and unknown device report time in CI. Verify that valid observations are stored and a failed lookup does not refresh their timestamps.
- **Complete when** one test drives the stub lookup through the API, PostgreSQL and rendered dashboard, and the failure cases are covered.

## 2. Confirm the provider contract and deploy the read-only flow

| Confirm with Dealdio | Use in the implementation |
| --- | --- |
| Sanitised response from `GET /devices/{deviceId}` for an enrolled Windows terminal | Verify response structure, Windows fields and fixture mapping. |
| Management API ID stability across a reboot or reconnect | Verify the persisted mapping separately from agent UDID persistence. |
| Timestamp meaning, update trigger and behaviour with the Monitor tab closed | Determine whether a timestamp supports a last check-in label. Agent monitor telemetry alone does not establish that the integration API can retrieve it continuously. |
| Available read-only service token scope and access from the UK server | Keep credentials in runtime configuration and verify the authorised lookup from the deployment host. |

- Deploy the dashboard and Python API to the existing UK server as one independently versioned service. Apply the database migration and verify the app's access to PostgreSQL. Keep the UI and API behind the deployment's operator authentication and enforce the operator's site scope in the API.
- Document configuration, a read-only smoke check and rollback to the previous deployed revision. Use sanitised fixtures in CI and keep live credentials out of Git and CI output.
- **Complete when** the UK server can look up the enrolled test terminal with read-only access, persist its observation and show it to an authorised operator.

## 3. Verify one manual device action

- Start with **Device Info** if Dealdio confirms that the management API can request it and retrieve the correlated result. Confirm command ID, result fields and whether the API polls or receives a callback before implementing that provider call.
- Use one audited API path for action requests. Record the operator, target, request, provider acceptance, agent acknowledgement and returned result separately where the provider exposes them. Show **Outcome unconfirmed** when the terminal outcome cannot be retrieved. For actions that change device state, record direct observation of that state where the test requires it.
- Use the Windows agent test workbook as acceptance criteria. It lists cases for Windows 10 and 11 with blank result columns. Record actual OS edition, agent version, observed outcome and date for each test run. Prioritise enrolment, identity stability and Device Info. Keep reboot, shutdown and kiosk tests for a separate test session on a dedicated terminal.
- The September master report describes missing policy pushes and cases where acknowledged commands stayed pending in the portal. Treat these as historical observations and verify whether the current deployment reproduces them. HTTP acceptance alone is insufficient evidence of execution.
- **Complete when** an operator can request the selected action on one test terminal and see a correlated, confirmed outcome. Tag `v0.1.0` only after the first verified Windows POS demonstration and successful CI on the release commit.

## 4. Introduce AI-assisted device management

- Start with a status explanation for a selected terminal. Adapt HOMEPOT Client's ordered validation envelope. Check provider response shape, device and site identity, evidence freshness and whether the evidence supports the requested conclusion. Show provenance and uncertainty in the dashboard.
- Review the dependencies of the original gate runner and result model before extracting code. Keep checks specific to MobiVisor's contract. Cover missing and stale evidence in CI.
- After the manual workflow is verified, let the AI propose the same supported action with the target, reason and evidence visible to an operator. Require explicit approval. Recheck permissions, device eligibility and action support before sending the approved request through the shared audited action path.
- **Complete when** the dashboard shows a grounded explanation and an authorised operator can review an evidence-backed proposal, with approval and outcome visible in the action record.

## Storage and delivery decisions

PostgreSQL owns restaurant and terminal mappings and records observations. Start with ordinary indexed tables. Reconsider a TimescaleDB hypertable once the sampling cadence, history queries and retention needs are known. Store action and approval records in ordinary relational tables when introduced. See the [database guide](../db/README.md).

Run shared local checks before pushing, review changes by PR and use GitHub Actions to verify migrations and application tests with synthetic data. Use the dedicated Windows terminal for authorised end-to-end verification. Keep device identifiers, credentials and raw provider responses out of issue or PR evidence.
