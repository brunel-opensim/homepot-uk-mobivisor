# Dashboard UI exploration (live document)

This is a living document for the "fancy" operator dashboard UI. It will evolve
as the MobiVisor team confirms device-status and tenant/org assignment support.

Last updated: 2026-12-01

## 1. Goal

Provide a clean, modern operator experience for the HOMEPOT UK demonstrator that
makes it easy to:

- See the health/status of all monitored devices at a glance.
- Drill into a device for history and management metadata.
- Discover devices reported by MobiVisor and add/remove them from monitoring.
- (Future) Assign devices/tenants to organisations and trigger supported actions.

The current app is a functional, server-rendered HTML prototype. This document
explores a richer UI without committing to a framework yet.

## 2. Personas

- **Operator** — signs in, monitors a single configured site, checks device
  status, adds/removes devices.
- **Partner (demo viewer)** — watches a guided demo; needs clear visual status
  and minimal clicks.
- **Admin (future)** — manages organisations/tenants and device assignment.

## 3. Information architecture

```mermaid
flowchart LR
    Login --> Dashboard
    Dashboard --> DeviceHistory[Device history]
    Dashboard --> Discover
    Discover --> AddDevice[Add device]
    Dashboard --> Settings[Org/tenant settings (future)]
```

Primary pages:

1. **Login** — email/password, CSRF-protected.
2. **Dashboard** — monitored devices table/cards with quick status.
3. **Discover** — MobiVisor-reported devices, Add/Mapped actions.
4. **Device history** — observation timeline for one device.
5. **Organisation/tenant view (future)** — assign devices to orgs/tenants.

## 4. Proposed "fancy" dashboard layout

### 4.1 Top bar

- App title: "HOMEPOT UK — Device Monitor"
- Site selector (future: multiple sites)
- User menu: signed-in email, Log out

### 4.2 Summary strip (cards)

- Monitored devices count
- Devices with recent management update
- Devices missing / unavailable
- Last refresh time

### 4.3 Device list

Two display modes (toggle):

- **Table view** (current, compact)
- **Card view** (fancy): one card per device with status pill, OS, model,
  environment, last management update, and quick actions.

Status pill ideas:

- Green: recent management update (< 24h)
- Amber: stale (> 24h)
- Grey: unknown

### 4.4 Quick actions per device

- View history
- Open JSON
- Remove from monitoring
- (Future) Assign to organisation/tenant
- (Future) Trigger supported action

## 5. Device status (pending MobiVisor support)

We need MobiVisor to provide a reliable, quick status signal. Open questions:

- Is `updatedAt` sufficient as a "last seen" proxy, or do we need a dedicated
  `lastCheckIn` / heartbeat timestamp?
- Does MobiVisor expose online/offline or agent health?
- Can we get environment/model consistently for all devices?

Until confirmed, keep `last_management_update` separate from connectivity and
label it clearly as "management update", not "online".

## 6. Tenant and site model (MobiVisor)

MobiVisor organises data by tenant/site, with a dedicated database per site.
Access is scoped so a site admin/technician only sees that site's devices.
URL prefixes distinguish tenants (e.g. `dealdio.*` vs `getfudo.*`), which
maps to partners such as Dealdio and GetFudo and their brands (McDonald's,
KFC, etc.).

Implications for this app:

- **Subdomain-based tenant resolution (recommended):** derive the tenant/site
  from the request host instead of a single `HOMEPOT_SITE_SLUG`.
- **Per-tenant MobiVisor tokens:** discovery and lookup use a token scoped to
  that tenant, so only that tenant's devices are visible.
- **Data isolation:** keep one deployment but resolve tenant context per
  request; alternatively run one instance per tenant if stricter isolation is
  required.
- **Device assignment:** tenant/org assignment may be owned by MobiVisor;
  this app should mirror or reference it rather than duplicate authority.

### 6.1 MobiVisor contract (from API docs v1.5)

- Multi-tenant: same server serves multiple tenants by separating data.
- Tenant is encoded in the **subdomain**: `https://<tenant>.mobivisor.com/...`
  (e.g. `https://homepot-win.mobivisor.com`).
- Authorization uses a **tenant-scoped JWT** in `Authorization: Bearer <token>`.
- Tokens can be restricted by route, IP, validity, and read/write/delete rights.
- Device objects include `environment`, `updatedAt`, and `status` fields such as
  `kernel_version`, `bor_secure_version_name`, and `device_model`, matching our
  current adapter mapping.

### 6.2 Tenant resolver interface (sketch)

Keep tenant resolution behind a small interface so local dev and production
can use different strategies without changing provider or database code.

```python
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class TenantContext:
    tenant: str          # e.g. "homepot-win"
    site_slug: str       # local site slug, e.g. "live-restaurant"
    base_url: str        # https://homepot-win.mobivisor.com
    token: str           # tenant-scoped JWT


class TenantResolver(Protocol):
    def resolve(
        self,
        host: str,
        headers: dict[str, str],
        config: "Config",
    ) -> TenantContext:
        \"\"\"Return tenant context for the current request.\"\"\"
        ...
```

Implementations:

- `EnvDefaultTenantResolver` — uses `HOMEPOT_SITE_SLUG` and
  `HOMEPOT_MOBIVISOR_BASE_URL` / `HOMEPOT_MOBIVISOR_TOKEN` (local dev).
- `HostTenantResolver` — parses the tenant from the request host
  (`<tenant>.mobivisor.com` or our own subdomain) and looks up token/base URL
  in a tenant registry.
- `HeaderTenantResolver` — reads `X-Tenant` for local/dev requests.

Tenant registry (draft):

- Environment: `HOMEPOT_TENANT_<NAME>_BASE_URL` and
  `HOMEPOT_TENANT_<NAME>_TOKEN`.
- Or a JSON file: `{"tenants": [{"name": "homepot-win", "site_slug": "...",
  "base_url": "...", "token": "..."}]}`.

Usage in the app:

- `create_app` accepts a `TenantResolver`.
- Each request resolves `TenantContext` and passes `base_url` / `token` to
  the provider and `site_slug` to `observe_site`.
- Tests keep using `EnvDefaultTenantResolver`.

### 6.3 Engineering implications

- Keep `HOMEPOT_MOBIVISOR_BASE_URL` as the tenant base URL (it already is).
- Multi-tenant support means multiple base URLs/tokens, selected by tenant.
- Local dev without a domain: use `HOMEPOT_SITE_SLUG` or a tenant env override
  as the default tenant; production resolves tenant from host.
- Our database site slug can be derived from the tenant host prefix or config.

### 6.1 Proposed request flow

```mermaid
flowchart LR
    Host[Request host] --> Tenant[Resolve tenant/site]
    Tenant --> Token[Select tenant token]
    Token --> Provider[MobiVisor adapter]
    Provider --> DB[(Project PostgreSQL)]
    DB --> UI[Dashboard for that tenant]
```

## 6. Tenant / organisation assignment (future) (legacy notes)

Requirements to clarify with MobiVisor:

- How are tenants/organisations represented in MobiVisor?
- Can a device belong to multiple orgs?
- Is assignment done in MobiVisor or in this app's database?
- What permissions/roles are needed?

Proposed data model (draft):

- `organisations(id, name, slug)`
- `organisation_devices(organisation_id, device_id)`
- Dashboard filter by organisation
- Discover shows org assignment badges

## 7. Wireframe (text)

```
+---------------------------------------------------------------+
| HOMEPOT UK | Site: Live Restaurant        user@example.com [out] |
+---------------------------------------------------------------+
| [Monitored: 3] [Recent: 2] [Stale: 1] [Unknown: 0]            |
+---------------------------------------------------------------+
| Devices                                    [Table] [Cards]     |
| +-----------------------------------------------------------+ |
| | Device | Env | Model | OS | Last mgmt update | Actions      | |
| | tevfik | Win | Windows | 10.0.26200 | 13 Aug 2026 ... | ... | |
| +-----------------------------------------------------------+ |
+---------------------------------------------------------------+
| [Discover devices]                                            |
+---------------------------------------------------------------+
```

## 8. Technology options

- Keep server-rendered HTML (current) and enhance with CSS + small JS.
- Move to a lightweight frontend (HTMX/Alpine) for partial updates.
- Full SPA (React/Vue) with a JSON API (more work, better interactivity).

Recommendation: start with enhanced server-rendered + HTMX for partial refresh,
then reassess.

## 9. Incremental plan

1. Polish current tables (status pills, formatting) — no framework change.
2. Add summary cards and view toggle.
3. Add auto-refresh for dashboard.
4. Add organisation/tenant model once MobiVisor confirms contract.
5. Add action submission once supported.

## 10. Open questions

- Exact device status contract from MobiVisor.
- Tenant/org representation and assignment API.
- Whether to support multiple sites in one UI.
- Authentication/authorisation model for org admins.

---

This document is intentionally a draft. Update it as requirements land.
