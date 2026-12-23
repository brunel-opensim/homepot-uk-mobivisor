import { useCallback, useEffect, useMemo, useState } from "react";
import {
  DashboardPayload,
  DeviceObservation,
  DeviceStatusKind,
  DeviceTypeFilter,
  classifyDeviceStatus,
  fetchDashboard,
  formatRelativeTime,
  formatShortClock,
  formatUtcTimestamp,
  inferDeviceType,
} from "../api/dashboard";
import { DeviceMonitorModal } from "../components/DeviceMonitorModal";
import { HealthCheckModal } from "../components/HealthCheckModal";

interface DashboardPageProps {
  username: string;
  loginUrl: string;
  onLogout: () => Promise<void>;
  onUnauthorized: () => void;
}

type KpiFilter = "all" | "active" | "semi_active" | "inactive";

const DEVICE_TYPE_CHIPS: DeviceTypeFilter[] = [
  "All types",
  "Ordering POS",
  "Kitchen Display",
  "Customer Display",
];

const INACTIVITY_OPTIONS = [
  { label: "Inactivity: 30 min", minutes: 30 },
  { label: "Inactivity: 60 min", minutes: 60 },
  { label: "Inactivity: 120 min", minutes: 120 },
  { label: "Inactivity: 24 h", minutes: 24 * 60 },
];

const PAGE_SIZE = 10;

function statusBadgeMeta(status: DeviceStatusKind): {
  label: string;
  className: string;
} {
  switch (status) {
    case "online":
      return { label: "Online", className: "status-pill-online" };
    case "semi_active":
      return { label: "Offline", className: "status-pill-offline" };
    case "inactive":
      return { label: "Inactive", className: "status-pill-inactive" };
    default:
      return { label: "Unknown", className: "status-pill-unknown" };
  }
}

export function DashboardPage({
  username,
  loginUrl,
  onLogout,
  onUnauthorized,
}: DashboardPageProps) {
  const [data, setData] = useState<DashboardPayload | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [fetchError, setFetchError] = useState<string>("");
  const [nowMs, setNowMs] = useState<number>(() => Date.now());

  const [globalSearch, setGlobalSearch] = useState<string>("");
  const [deviceSearch, setDeviceSearch] = useState<string>("");
  const [selectedSite, setSelectedSite] = useState<string>("all");
  const [kpiFilter, setKpiFilter] = useState<KpiFilter>("all");
  const [typeFilter, setTypeFilter] = useState<DeviceTypeFilter>("All types");
  const [inactivityMinutes, setInactivityMinutes] = useState<number>(120);
  const [page, setPage] = useState<number>(1);

  const [healthDevice, setHealthDevice] = useState<DeviceObservation | null>(
    null
  );
  const [monitorDevice, setMonitorDevice] = useState<DeviceObservation | null>(
    null
  );
  const [loggingOut, setLoggingOut] = useState<boolean>(false);

  const loadDashboard = useCallback(
    async (isManual: boolean = false) => {
      if (isManual) {
        setRefreshing(true);
      }
      setFetchError("");
      try {
        const payload = await fetchDashboard();
        setData(payload);
        setNowMs(Date.now());
      } catch (err) {
        if (err instanceof Error && err.message === "UNAUTHORIZED") {
          onUnauthorized();
          return;
        }
        setFetchError("Can't reach the MobiVisor Site API");
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [onUnauthorized]
  );

  useEffect(() => {
    void loadDashboard(false);
    const syncTimer = window.setInterval(() => {
      void loadDashboard(false);
    }, 60_000);
    const clockTimer = window.setInterval(() => {
      setNowMs(Date.now());
    }, 5_000);
    return () => {
      window.clearInterval(syncTimer);
      window.clearInterval(clockTimer);
    };
  }, [loadDashboard]);

  const devices = data?.devices ?? [];

  const counts = useMemo(() => {
    let active = 0;
    let semiActive = 0;
    let inactive = 0;
    for (const dev of devices) {
      const kind = classifyDeviceStatus(dev, inactivityMinutes, nowMs);
      if (kind === "online") active += 1;
      else if (kind === "semi_active") semiActive += 1;
      else if (kind === "inactive") inactive += 1;
    }
    return {
      total: devices.length,
      active,
      semiActive,
      inactive,
    };
  }, [devices, inactivityMinutes, nowMs]);

  const filteredDevices = useMemo(() => {
    const q1 = globalSearch.trim().toLowerCase();
    const q2 = deviceSearch.trim().toLowerCase();

    return devices.filter((dev) => {
      const kind = classifyDeviceStatus(dev, inactivityMinutes, nowMs);
      if (kpiFilter === "active" && kind !== "online") return false;
      if (kpiFilter === "semi_active" && kind !== "semi_active") return false;
      if (kpiFilter === "inactive" && kind !== "inactive") return false;

      const devType = inferDeviceType(dev);
      if (
        typeFilter !== "All types" &&
        devType.toLowerCase() !== typeFilter.toLowerCase()
      ) {
        return false;
      }

      const haystack = [
        dev.name,
        dev.device_id,
        dev.model || "",
        dev.operating_system || "",
        dev.environment || "",
        devType,
      ]
        .join(" ")
        .toLowerCase();

      if (q1 && !haystack.includes(q1)) return false;
      if (q2 && !haystack.includes(q2)) return false;
      return true;
    });
  }, [
    devices,
    globalSearch,
    deviceSearch,
    kpiFilter,
    typeFilter,
    inactivityMinutes,
    nowMs,
  ]);

  const totalPages = Math.max(1, Math.ceil(filteredDevices.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageStart = (safePage - 1) * PAGE_SIZE;
  const pageDevices = filteredDevices.slice(pageStart, pageStart + PAGE_SIZE);

  useEffect(() => {
    setPage(1);
  }, [globalSearch, deviceSearch, kpiFilter, typeFilter, inactivityMinutes]);

  const apiConnected =
    !fetchError && (data ? data.api_connection.connected : true);

  const displayBaseUrl =
    data?.api_connection.base_url ||
    loginUrl ||
    (data?.api_connection.mode === "synthetic"
      ? "Synthetic demo mode"
      : "MobiVisor API");

  const syncedAt = data?.api_connection.synced_at || null;
  const tenantTitle = loginUrl
    ? loginUrl.replace(/^https?:\/\//, "").split(".")[0]
    : data?.tenant || "homepot";
  const siteTitle = data?.site.name || "Demo Restaurant";

  function pct(part: number): string {
    if (counts.total <= 0) return "0%";
    return `${Math.round((part / counts.total) * 100)}%`;
  }

  async function handleSignOut() {
    setLoggingOut(true);
    try {
      await onLogout();
    } finally {
      setLoggingOut(false);
    }
  }

  return (
    <div className="dash-shell">
      <div className="dash-container">
        {apiConnected ? (
          <div className="api-strip api-strip-ok" role="status">
            <div className="api-strip-left">
              <span className="strip-dot strip-dot-ok" aria-hidden="true" />
              <span className="strip-text-ok">
                <strong>MobiVisor Site API connected successfully</strong> ·{" "}
                {displayBaseUrl}
              </span>
            </div>
            <div className="api-strip-right">
              <span className="strip-sync-meta">
                Last sync {syncedAt ? formatRelativeTime(syncedAt, nowMs) : "just now"}{" "}
                · auto every 60 s
              </span>
              <button
                type="button"
                className="strip-icon-btn"
                title="Refresh MobiVisor Site API status"
                aria-label="Refresh MobiVisor Site API status"
                onClick={() => void loadDashboard(true)}
                disabled={refreshing}
              >
                ↻
              </button>
            </div>
          </div>
        ) : (
          <div className="api-strip api-strip-err" role="alert">
            <div className="api-strip-left">
              <span className="strip-dot strip-dot-err" aria-hidden="true" />
              <span className="strip-text-err">
                <strong>
                  {fetchError ||
                    data?.api_connection.error ||
                    "Can't reach the MobiVisor Site API"}
                </strong>{" "}
                · showing data from {formatShortClock(syncedAt)} (
                {formatRelativeTime(syncedAt, nowMs)})
              </span>
            </div>
            <button
              type="button"
              className="strip-retry-btn"
              onClick={() => void loadDashboard(true)}
            >
              {refreshing ? "Retrying…" : "Retry"}
            </button>
          </div>
        )}
      </div>

      <header className="dash-topbar">
        <div className="dash-container dash-topbar-inner">
          <div className="topbar-left">
            <div className="search-input-wrap topbar-search">
              <input
                type="search"
                className="search-input"
                placeholder="Search devices, apps, policies…"
                value={globalSearch}
                onChange={(e) => setGlobalSearch(e.target.value)}
                aria-label="Search devices, apps, policies"
              />
              <span className="search-icon" aria-hidden="true">
                ⌕
              </span>
            </div>

            <select
              className="site-select"
              value={selectedSite}
              onChange={(e) => setSelectedSite(e.target.value)}
              aria-label="Filter by restaurant site"
            >
              <option value="all">All restaurant sites</option>
              <option value={data?.site.slug || "demo-restaurant"}>
                {siteTitle}
              </option>
            </select>
          </div>

          <div className="topbar-right">
            <button
              type="button"
              className="bell-btn"
              aria-label="Notifications"
              title="Read-only monitoring active"
            >
              🔔
            </button>
            <div className="user-chip">
              <div className="user-avatar" aria-hidden="true">
                {(username || "A").slice(0, 1).toUpperCase()}
              </div>
              <div className="user-meta">
                <span className="user-name">{username || "admin"}</span>
                <span className="user-role">Administrator · EN</span>
              </div>
            </div>
            <button
              type="button"
              className="btn-pill btn-outline signout-btn"
              onClick={() => void handleSignOut()}
              disabled={loggingOut}
            >
              {loggingOut ? "Signing out…" : "Log out"}
            </button>
          </div>
        </div>
      </header>

      <main className="dash-container dash-main">
        <div className="dash-title-row">
          <div>
            <nav className="breadcrumb" aria-label="Breadcrumb">
              Dashboard
            </nav>
            <h1 className="dash-title">
              {tenantTitle} · {siteTitle}
            </h1>
          </div>
          <button
            type="button"
            className="btn-pill btn-outline refresh-btn"
            onClick={() => void loadDashboard(true)}
            disabled={refreshing}
          >
            {refreshing ? "↻ Refreshing…" : "↻ Refresh data"}
          </button>
        </div>

        <section className="kpi-grid" aria-label="Device status summary">
          <button
            type="button"
            className={`kpi-card ${kpiFilter === "all" ? "kpi-card-selected" : ""}`}
            onClick={() => setKpiFilter("all")}
          >
            <div className="kpi-label">Total</div>
            <div className="kpi-body">
              <span className="kpi-value kpi-total">{counts.total}</span>
              <span className="kpi-bar-track">
                <span
                  className="kpi-bar-fill kpi-bar-total"
                  style={{ width: counts.total > 0 ? "100%" : "0%" }}
                />
              </span>
            </div>
          </button>

          <button
            type="button"
            className={`kpi-card ${kpiFilter === "active" ? "kpi-card-selected" : ""}`}
            onClick={() =>
              setKpiFilter((prev) => (prev === "active" ? "all" : "active"))
            }
          >
            <div className="kpi-label">Active</div>
            <div className="kpi-body">
              <span className="kpi-value kpi-active">{counts.active}</span>
              <span className="kpi-bar-track">
                <span
                  className="kpi-bar-fill kpi-bar-active"
                  style={{ width: pct(counts.active) }}
                />
              </span>
            </div>
          </button>

          <button
            type="button"
            className={`kpi-card ${kpiFilter === "semi_active" ? "kpi-card-selected" : ""}`}
            onClick={() =>
              setKpiFilter((prev) =>
                prev === "semi_active" ? "all" : "semi_active"
              )
            }
          >
            <div className="kpi-label">Semi active</div>
            <div className="kpi-body">
              <span className="kpi-value kpi-semi">{counts.semiActive}</span>
              <span className="kpi-bar-track">
                <span
                  className="kpi-bar-fill kpi-bar-semi"
                  style={{ width: pct(counts.semiActive) }}
                />
              </span>
            </div>
          </button>

          <button
            type="button"
            className={`kpi-card ${kpiFilter === "inactive" ? "kpi-card-selected" : ""}`}
            onClick={() =>
              setKpiFilter((prev) => (prev === "inactive" ? "all" : "inactive"))
            }
          >
            <div className="kpi-label">Inactive</div>
            <div className="kpi-body">
              <span className="kpi-value kpi-inactive">{counts.inactive}</span>
              <span className="kpi-bar-track">
                <span
                  className="kpi-bar-fill kpi-bar-inactive"
                  style={{ width: pct(counts.inactive) }}
                />
              </span>
            </div>
          </button>
        </section>

        <section className="filter-bar" aria-label="Filter devices">
          <div className="search-input-wrap filter-search">
            <input
              type="search"
              className="search-input"
              placeholder="Search devices…"
              value={deviceSearch}
              onChange={(e) => setDeviceSearch(e.target.value)}
              aria-label="Search devices"
            />
            <span className="search-icon" aria-hidden="true">
              ⌕
            </span>
          </div>

          <div className="chip-group" role="group" aria-label="Device types">
            {DEVICE_TYPE_CHIPS.map((chip) => (
              <button
                key={chip}
                type="button"
                className={`btn-pill type-chip ${
                  typeFilter === chip ? "btn-primary" : "btn-outline"
                }`}
                onClick={() => setTypeFilter(chip)}
              >
                {chip}
              </button>
            ))}
          </div>

          <select
            className="inactivity-select"
            value={inactivityMinutes}
            onChange={(e) => setInactivityMinutes(Number(e.target.value))}
            aria-label="Inactivity threshold"
          >
            {INACTIVITY_OPTIONS.map((opt) => (
              <option key={opt.minutes} value={opt.minutes}>
                {opt.label}
              </option>
            ))}
          </select>
        </section>

        <section className="table-card">
          <div className="table-scroll">
            <table className="devices-table">
              <thead>
                <tr>
                  <th>Device</th>
                  <th>Model</th>
                  <th>Status</th>
                  <th>Last seen</th>
                  <th>Single App</th>
                  <th>Health check</th>
                  <th>View</th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr>
                    <td colSpan={7} className="table-empty">
                      Loading devices…
                    </td>
                  </tr>
                ) : pageDevices.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="table-empty">
                      No matching devices found.
                    </td>
                  </tr>
                ) : (
                  pageDevices.map((dev, index) => {
                    const statusKind = classifyDeviceStatus(
                      dev,
                      inactivityMinutes,
                      nowMs
                    );
                    const badge = statusBadgeMeta(statusKind);
                    const devType = inferDeviceType(dev);
                    return (
                      <tr key={dev.device_db_id || dev.device_id}>
                        <td>
                          <button
                            type="button"
                            className="device-name-link"
                            onClick={() => setMonitorDevice(dev)}
                          >
                            {dev.name}
                          </button>
                          <div className="device-subline">
                            {dev.operating_system || "Unknown OS"} · {devType}
                          </div>
                        </td>
                        <td>{dev.model || "Unknown"}</td>
                        <td>
                          <span className={`status-pill ${badge.className}`}>
                            <span className="status-dot" aria-hidden="true" />
                            {badge.label}
                          </span>
                        </td>
                        <td
                          className="muted-cell"
                          title={formatUtcTimestamp(dev.last_management_update)}
                        >
                          {formatRelativeTime(
                            dev.last_management_update,
                            nowMs
                          )}
                        </td>
                        <td>—</td>
                        <td>
                          <button
                            type="button"
                            className="btn-pill btn-soft-blue"
                            onClick={() => setHealthDevice(dev)}
                          >
                            ♥ Health check
                          </button>
                        </td>
                        <td>
                          <button
                            type="button"
                            className={`btn-pill ${
                              index === 0 ? "btn-primary" : "btn-outline"
                            }`}
                            onClick={() => setMonitorDevice(dev)}
                          >
                            View →
                          </button>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </section>

        <div className="pagination-row">
          <span className="pagination-summary">
            {filteredDevices.length === 0
              ? "Showing 0 of 0"
              : `Showing ${pageStart + 1}–${pageStart + pageDevices.length} of ${filteredDevices.length}`}
          </span>
          <div className="pagination-controls">
            <button
              type="button"
              className="page-btn"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              aria-label="Previous page"
            >
              ‹
            </button>
            {Array.from({ length: totalPages }, (_, idx) => idx + 1).map(
              (pageNum) => (
                <button
                  key={pageNum}
                  type="button"
                  className={`page-btn ${
                    pageNum === safePage ? "page-btn-active" : ""
                  }`}
                  onClick={() => setPage(pageNum)}
                >
                  {pageNum}
                </button>
              )
            )}
            <button
              type="button"
              className="page-btn"
              disabled={safePage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              aria-label="Next page"
            >
              ›
            </button>
          </div>
        </div>
      </main>

      {healthDevice ? (
        <HealthCheckModal
          device={healthDevice}
          inactivityMinutes={inactivityMinutes}
          syncedAt={syncedAt}
          onClose={() => setHealthDevice(null)}
          onOpenMonitor={(dev) => {
            setHealthDevice(null);
            setMonitorDevice(dev);
          }}
        />
      ) : null}

      {monitorDevice ? (
        <DeviceMonitorModal
          device={monitorDevice}
          onClose={() => setMonitorDevice(null)}
        />
      ) : null}
    </div>
  );
}
