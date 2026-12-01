# MobiVisor requirements tracker

This document tracks outstanding requirements and questions for the HOMEPOT UK
read-only MobiVisor integration. It is intentionally redacted: it does not
contain credentials, tokens, raw API payloads, or device identifiers.

Statuses:

- `[ ]` Open
- `[x]` Answered, accepted, or implemented

Last updated: 2026-12-01

## Currently verified

- [x] R-001 MobiVisor management API is reachable with the configured read-only token.
- [x] R-002 `GET /devices/{deviceId}` returns the expected device record.
- [x] R-003 `GET /devices` returns a JSON array.
- [x] R-004 The adapter validates the response envelope, device ID, OS, and agent version.
- [x] R-005 `updatedAt` is available as `last_management_update`.
- [x] R-006 Login-only operator authentication is implemented.
- [x] R-007 Device terminology and legacy redirects are implemented.
- [x] R-008 The local database has a site-to-device mapping for the pilot.
- [x] R-009 The dashboard and history pages do not infer online/offline or POS health from API availability.

## Site scoping

- [ ] R-101 Confirm whether MobiVisor has a site, organisation, tenant, or location concept for devices.
- [ ] R-102 Confirm whether `groups` represents a site/grouping or a policy/application group.
- [ ] R-103 Confirm why `groups` is empty for all 11 returned devices.
- [ ] R-104 Confirm whether `/locations` or `lastLocation.enteredLocations` can identify a site.
- [ ] R-105 Confirm whether `GET /devices` supports server-side `site`, `group`, or `location` filtering, and what values are valid.
- [ ] R-106 Provide a verified approved-device roster for `live-restaurant`.

## Device connectivity and health

- [ ] R-201 Confirm the exact field or calculation behind the MobiVisor UI online indicator.
- [ ] R-202 Confirm whether that signal is available through `GET /devices` and `GET /devices/{deviceId}`.
- [ ] R-203 Confirm the meaning, allowed values, and staleness threshold of `status.network_oper_state`.
- [ ] R-204 Confirm the meaning of the Monitor tab state shown as `SEMI ACTIVE`.
- [ ] R-205 Confirm how long a device disconnect takes to register.
- [ ] R-206 Confirm which Monitor-tab fields are stable API fields rather than UI-only calculations.
- [ ] R-207 Provide sanitised connected and disconnected responses for the same device, with the Monitor tab closed.
- [ ] R-208 Confirm whether a small read-only status endpoint can be added for the pilot.

## Check-in and timestamp semantics

- [ ] R-301 Confirm which field represents the device or agent last check-in.
- [ ] R-302 Confirm whether `updatedAt` updates only on device or agent reports.
- [ ] R-303 Confirm why `lastActivityData.sessions` is empty.
- [ ] R-304 Confirm why `lastRespondedCommand` is empty.
- [ ] R-305 Confirm the trigger and update cadence for `updatedAt`.

## Multi-tenant and tenant URLs

- [ ] R-501 Confirm the tenant base URL for the Dealdio pilot (and any brands under it).
- [ ] R-502 Confirm whether tokens are issued per tenant and how to request them.
- [ ] R-503 Confirm whether one token can span multiple tenants or is strictly scoped.
- [ ] R-504 Confirm how tenant identity is represented (subdomain only, JWT claim, or both).
- [ ] R-505 Confirm whether device assignment to organisations/tenants is owned by MobiVisor.
- [ ] R-506 Confirm whether a read-only status endpoint or tenant summary is available.

## Deferred features

- [ ] R-401 Raise an issue feature remains on hold.
- [ ] R-402 Device Info action integration remains deferred until the command and acknowledgement contract is confirmed.

## Decisions made so far

- [x] D-001 `config.site_slug` is the only authority for the pilot site.
- [x] D-002 Caller-supplied `site` values are rejected.
- [x] D-003 Discovery is filtered to the local site-to-device allowlist.
- [x] D-004 Add re-enables a device only; it does not insert, move, or rename.
- [x] D-005 Remove requires a `db_id` in the configured site.
- [x] D-006 `Last check-in` remains `Unknown` until a report timestamp is verified.
- [x] D-007 The dashboard does not show an online or health badge.
- [x] D-008 `Source` is retained in JSON but removed from the HTML tables.
- [x] D-009 `Lookup time (UTC)` is retained in JSON but removed from the HTML tables.

## Notes

- Requirements are answered by Dealdio/MobiVisor through email or documentation.
- When an item is answered, update its checkbox and add a short answer summary below it.
- Do not add credentials, tokens, raw payloads, or device identifiers to this file.
