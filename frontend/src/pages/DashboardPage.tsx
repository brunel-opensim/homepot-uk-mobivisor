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

const DEFAULT_INACTIVITY_MINUTES = 120;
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

  const [searchQuery, setSearchQuery] = useState<string>("");
  const [selectedSite, setSelectedSite] = useState<string>("all");
  const [kpiFilter, setKpiFilter] = useState<KpiFilter>("all");
  const [typeFilter, setTypeFilter] = useState<DeviceTypeFilter>("All types");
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
      const kind = classifyDeviceStatus(dev, DEFAULT_INACTIVITY_MINUTES, nowMs);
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
  }, [devices, nowMs]);

  const typeCounts = useMemo(() => {
    const map: Record<DeviceTypeFilter, number> = {
      "All types": devices.length,
      "Ordering POS": 0,
      "Kitchen Display": 0,
      "Customer Display": 0,
    };
    for (const dev of devices) {
      const kind = inferDeviceType(dev);
      if (kind === "Ordering POS") map["Ordering POS"] += 1;
      else if (kind === "Kitchen Display") map["Kitchen Display"] += 1;
      else if (kind === "Customer Display") map["Customer Display"] += 1;
    }
    return map;
  }, [devices]);

  const filteredDevices = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();

    return devices.filter((dev) => {
      const kind = classifyDeviceStatus(dev, DEFAULT_INACTIVITY_MINUTES, nowMs);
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

      if (q) {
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
        if (!haystack.includes(q)) return false;
      }

      return true;
    });
  }, [devices, searchQuery, kpiFilter, typeFilter, nowMs]);

  const totalPages = Math.max(1, Math.ceil(filteredDevices.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageStart = (safePage - 1) * PAGE_SIZE;
  const pageDevices = filteredDevices.slice(pageStart, pageStart + PAGE_SIZE);

  useEffect(() => {
    setPage(1);
  }, [searchQuery, kpiFilter, typeFilter]);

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
      <header className="dash-topbar">
        <div className="dash-container dash-topbar-inner">
          <div className="topbar-left">
            <div className="topbar-brand" aria-label="HOMEPOT UK">
              <span className="brand-mark" aria-hidden="true">
                <svg width="18" height="18" viewBox="0 0 28 28" fill="none">
                  <rect
                    x="3"
                    y="4.5"
                    width="22"
                    height="15.5"
                    rx="2.5"
                    stroke="currentColor"
                    strokeWidth="2"
                  />
                  <path
                    d="M10 23.5H18M14 20V23.5"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                  />
                  <path
                    d="M8.5 13.5L12 10L15 12.5L19.5 8.5"
                    stroke="#60A5FA"
                    strokeWidth="2.2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </span>
              <span className="brand-name">HOMEPOT UK</span>
            </div>

            <div className="search-input-wrap topbar-search">
              <span className="search-icon" aria-hidden="true">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none">
                  <circle
                    cx="11"
                    cy="11"
                    r="7"
                    stroke="currentColor"
                    strokeWidth="2"
                  />
                  <path
                    d="M20 20L16.2 16.2"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                  />
                </svg>
              </span>
              <input
                type="search"
                className="search-input"
                placeholder="Search devices"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                aria-label="Search devices"
              />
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
              title="Monitoring active"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                <path
                  d="M15 17H5L6.4 15.2C6.8 14.7 7 14.1 7 13.4V10C7 7.2 9.2 5 12 5C14.8 5 17 7.2 17 10V13.4C17 14.1 17.2 14.7 17.6 15.2L19 17H15ZM10 19C10.5 19.9 11.2 20.5 12 20.5C12.8 20.5 13.5 19.9 14 19"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              <span className="bell-dot" aria-hidden="true" />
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
        {apiConnected ? (
          <div className="api-strip api-strip-ok" role="status">
            <div className="api-strip-left">
              <span className="strip-dot strip-dot-ok" aria-hidden="true" />
              <span className="strip-text-ok">
                <strong>MobiVisor Site API connected successfully</strong> ·{" "}
                <span className="strip-url">{displayBaseUrl}</span>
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
                <svg
                  width="13"
                  height="13"
                  viewBox="0 0 24 24"
                  fill="none"
                  className={refreshing ? "spin-svg" : ""}
                >
                  <path
                    d="M21 12A9 9 0 1 1 18.36 5.64L21 8M21 3V8H16"
                    stroke="currentColor"
                    strokeWidth="2.2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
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

        <div className="dash-title-row">
          <div>
            <nav className="breadcrumb" aria-label="Breadcrumb">
              <span className="breadcrumb-pill">Dashboard</span>
              <span aria-hidden="true"> / </span>
              <span>Devices</span>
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
            <svg
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              className={refreshing ? "spin-svg" : ""}
              aria-hidden="true"
            >
              <path
                d="M21 12A9 9 0 1 1 18.36 5.64L21 8M21 3V8H16"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            {refreshing ? "Refreshing…" : "Refresh data"}
          </button>
        </div>

        <section className="kpi-grid" aria-label="Device status summary">
          <button
            type="button"
            className={`kpi-card ${kpiFilter === "all" ? "kpi-card-selected" : ""}`}
            onClick={() => setKpiFilter("all")}
          >
            <div className="kpi-top">
              <span className="kpi-label">Total devices</span>
              <span className="kpi-icon kpi-icon-total" aria-hidden="true">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none">
                  <rect
                    x="3"
                    y="4"
                    width="18"
                    height="12"
                    rx="2"
                    stroke="currentColor"
                    strokeWidth="2"
                  />
                  <path
                    d="M8 20H16M12 16V20"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                  />
                </svg>
              </span>
            </div>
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
            <div className="kpi-top">
              <span className="kpi-label">Active</span>
              <span className="kpi-icon kpi-icon-active" aria-hidden="true">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none">
                  <path
                    d="M5 13L9 17L19 7"
                    stroke="currentColor"
                    strokeWidth="2.2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </span>
            </div>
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
            <div className="kpi-top">
              <span className="kpi-label">Semi active</span>
              <span className="kpi-icon kpi-icon-semi" aria-hidden="true">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none">
                  <circle
                    cx="12"
                    cy="12"
                    r="8"
                    stroke="currentColor"
                    strokeWidth="2"
                  />
                  <path
                    d="M12 8V12L14.5 13.5"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                  />
                </svg>
              </span>
            </div>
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
            <div className="kpi-top">
              <span className="kpi-label">Inactive</span>
              <span className="kpi-icon kpi-icon-inactive" aria-hidden="true">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none">
                  <path
                    d="M12 8V13M12 16.5H12.01"
                    stroke="currentColor"
                    strokeWidth="2.2"
                    strokeLinecap="round"
                  />
                  <circle
                    cx="12"
                    cy="12"
                    r="9"
                    stroke="currentColor"
                    strokeWidth="1.8"
                  />
                </svg>
              </span>
            </div>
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

        <section className="filter-bar" aria-label="Filter devices by type">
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
                <span>{chip}</span>
                <span
                  className={`chip-count ${
                    typeFilter === chip ? "chip-count-active" : ""
                  }`}
                >
                  {typeCounts[chip]}
                </span>
              </button>
            ))}
          </div>
          <span className="filter-summary">
            {filteredDevices.length}{" "}
            {filteredDevices.length === 1 ? "device" : "devices"} shown
          </span>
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
                      DEFAULT_INACTIVITY_MINUTES,
                      nowMs
                    );
                    const badge = statusBadgeMeta(statusKind);
                    const devType = inferDeviceType(dev);
                    return (
                      <tr key={dev.device_db_id || dev.device_id}>
                        <td>
                          <div className="device-cell">
                            <span className="device-avatar" aria-hidden="true">
                              <svg
                                width="15"
                                height="15"
                                viewBox="0 0 24 24"
                                fill="none"
                              >
                                <rect
                                  x="3"
                                  y="4"
                                  width="18"
                                  height="12"
                                  rx="2"
                                  stroke="currentColor"
                                  strokeWidth="1.9"
                                />
                                <path
                                  d="M8 20H16M12 16V20"
                                  stroke="currentColor"
                                  strokeWidth="1.9"
                                  strokeLinecap="round"
                                />
                              </svg>
                            </span>
                            <div>
                              <button
                                type="button"
                                className="device-name-link"
                                onClick={() => setMonitorDevice(dev)}
                              >
                                {dev.name}
                              </button>
                              <div className="device-subline">
                                {dev.operating_system || "Unknown OS"} ·{" "}
                                {devType}
                              </div>
                            </div>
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
                        <td className="muted-cell">—</td>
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
          inactivityMinutes={DEFAULT_INACTIVITY_MINUTES}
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
