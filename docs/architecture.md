# UK MobiVisor demonstrator

The HOMEPOT UK food and restaurant use case has two independently deployed implementations. HOMEPOT Client uses its own dashboard, backend and endpoint agent. This repository provides an operator dashboard and a Python integration API for Windows POS terminals enrolled in MobiVisor.

The Korean taxi demonstrator provides the reference pattern. Its platform sends a device request through an MDM Integration Hub, which maps the device ID, calls MobiVisor and returns the outcome. The UK Integration API plays that role for restaurant operators.

**Current implementation:** Only the read-only lookup path exists today: the
API resolves the seeded demo terminal, calls a stub provider and records an
observation. Authentication, action submission, outcome recording and AI
features below are target designs tracked in the [roadmap](roadmap.md).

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

| Component | Responsibility |
| --- | --- |
| UK operator dashboard | List terminals by restaurant site, show the last reported check-in and display permitted actions and their outcomes. |
| UK Integration API | Enforce site access, map terminals to MobiVisor device IDs, keep provider credentials server-side and record the operator, action and outcome. |
| MobiVisor | Manage enrolment, device check-ins and command delivery through the Windows agent integration already tested by the UK team. |
| Windows POS terminal | Run the POS application and the MobiVisor Windows agent. Orders and transactions continue through the existing POS systems. |

The existing UK server will host the dashboard and integration API. A device check-in indicates when the terminal last reported to MobiVisor. POS application health would require its own signal. If command submission times out or the outcome is unavailable, the interface should show that uncertainty.

## First demonstrator milestone

Use one restaurant site, one enrolled Windows POS terminal and one previously tested action.

1. Use a stub MobiVisor service to develop the device list, site access controls and action history. Cover accepted, confirmed and unavailable outcomes in CI.
2. Deploy the dashboard and API to the existing server. Verify connectivity with a read-only device lookup and confirm the device and last check-in are displayed.
3. Run the selected action on the dedicated test terminal and verify that the dashboard records the provider response and the confirmed outcome.

Use the Korean partner's command walkthrough and the UK team's Windows integration examples to confirm the provider request and result contract, including whether outcomes are retrieved by polling or delivered by callback. Agree the specific demo action and deployment configuration before the live test.

## AI-assisted device management

HOMEPOT Client provides two patterns for this demonstrator: an ordered [validation envelope](https://github.com/brunel-opensim/homepot-client/blob/main/docs/ai-validation-gates.md) for evidence, and [approval-gated device delegation](https://github.com/brunel-opensim/homepot-client/blob/main/docs/ai-delegation-plan.md) for actions.

Start with a device status explanation grounded in MobiVisor data for a selected terminal. Validate the provider response, the terminal identity and site, and the freshness of the evidence. Show the source, last check-in and any missing evidence. A last check-in alone cannot establish whether the POS application is healthy.

Once the manual action workflow is verified, let the AI propose that same supported action. Show the target, evidence and rationale to the operator for explicit approval. The UK Integration API should recheck site permissions, device eligibility and action support before using the same audited command path as the operator dashboard. Record approval, submission and the confirmed device outcome as distinct events.

The reusable candidates are the gate result model and ordered runner. Check their dependencies before extracting code. Define MobiVisor-specific evidence and policy checks against the provider contract. Keep the first milestone focused on the manual workflow, with structured device evidence and action outcomes available for the later AI path.
