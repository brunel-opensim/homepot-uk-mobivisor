import { BackendUnavailableError } from "./auth";

export interface DeviceObservation {
  name: string;
  device_id: string;
  device_db_id: number;
  site: string;
  operating_system: string | null;
  agent_version: string | null;
  environment: string | null;
  model: string | null;
  source: string;
  observed_at: string;
  device_reported_at: string | null;
  last_management_update: string | null;
}

export interface ApiConnectionInfo {
  connected: boolean;
  mode: "live" | "synthetic";
  base_url: string | null;
  synced_at: string;
  error: string | null;
}

export interface DashboardPayload {
  site: {
    slug: string;
    name: string;
  };
  tenant: string;
  api_connection: ApiConnectionInfo;
  devices: DeviceObservation[];
}

export interface HistoryRecord {
  observed_at: string;
  device_reported_at: string | null;
  source: string;
  operating_system: string | null;
  agent_version: string | null;
  last_management_update: string | null;
  environment: string | null;
  model: string | null;
}

export type DeviceStatusKind =
  | "online"
  | "semi_active"
  | "inactive"
  | "unknown";

export type DeviceTypeFilter =
  | "All types"
  | "Ordering POS"
  | "Kitchen Display"
  | "Customer Display";

export async function fetchDashboard(): Promise<DashboardPayload> {
  let response: Response;
  try {
    response = await fetch("/api/devices", {
      method: "GET",
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    });
  } catch {
    throw new BackendUnavailableError();
  }

  if (response.status === 401) {
    throw new Error("UNAUTHORIZED");
  }

  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    throw new BackendUnavailableError();
  }

  const nowIso = new Date().toISOString();

  if (!response.ok) {
    let errText = "Can't reach the MobiVisor Site API";
    try {
      const errBody = (await response.json()) as { error?: string };
      if (errBody.error) {
        errText = errBody.error;
      }
    } catch {
      // Keep default error text.
    }
    return {
      site: { slug: "default", name: "Demo Restaurant" },
      tenant: "homepot",
      api_connection: {
        connected: false,
        mode: "synthetic",
        base_url: null,
        synced_at: nowIso,
        error: errText,
      },
      devices: [],
    };
  }

  const devices = (await response.json()) as DeviceObservation[];
  const isLive = devices.some((d) => d.source === "mobivisor");
  const siteName = devices[0]?.site || "Demo Restaurant";

  return {
    site: {
      slug: siteName.toLowerCase().replace(/\s+/g, "-"),
      name: siteName,
    },
    tenant: "homepot",
    api_connection: {
      connected: true,
      mode: isLive ? "live" : "synthetic",
      base_url: null,
      synced_at: devices[0]?.observed_at || nowIso,
      error: null,
    },
    devices,
  };
}

export async function fetchDeviceHistory(
  deviceName: string
): Promise<HistoryRecord[]> {
  const response = await fetch(
    `/api/devices/${encodeURIComponent(deviceName)}/history`,
    {
      method: "GET",
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    }
  );
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  return (await response.json()) as HistoryRecord[];
}

export function classifyDeviceStatus(
  device: DeviceObservation,
  inactivityMinutes: number,
  nowMs: number = Date.now()
): DeviceStatusKind {
  if (!device.last_management_update) {
    return "unknown";
  }
  const updatedMs = Date.parse(device.last_management_update);
  if (Number.isNaN(updatedMs)) {
    return "unknown";
  }
  const ageMinutes = Math.max(0, (nowMs - updatedMs) / 60_000);
  if (ageMinutes <= inactivityMinutes * 0.5) {
    return "online";
  }
  if (ageMinutes <= inactivityMinutes) {
    return "semi_active";
  }
  return "inactive";
}

export function inferDeviceType(device: DeviceObservation): string {
  const env = (device.environment || "").trim();
  if (env) {
    return env;
  }
  const upperName = device.name.toUpperCase();
  if (upperName.includes("KDS") || upperName.includes("KITCHEN")) {
    return "Kitchen Display";
  }
  if (upperName.includes("CDS") || upperName.includes("CUSTOMER")) {
    return "Customer Display";
  }
  return "Ordering POS";
}

export function formatRelativeTime(
  isoValue: string | null,
  nowMs: number = Date.now()
): string {
  if (!isoValue) {
    return "Unknown";
  }
  const parsedMs = Date.parse(isoValue);
  if (Number.isNaN(parsedMs)) {
    return isoValue;
  }
  const diffSec = Math.max(0, Math.floor((nowMs - parsedMs) / 1000));
  if (diffSec < 60) {
    return `${diffSec} s ago`;
  }
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) {
    return `${diffMin} min ago`;
  }
  const diffHours = Math.floor(diffMin / 60);
  if (diffHours < 24) {
    return `${diffHours} h ago`;
  }
  const diffDays = Math.floor(diffHours / 24);
  return `${diffDays} ${diffDays === 1 ? "day" : "days"} ago`;
}

export function formatShortClock(isoValue: string | null): string {
  if (!isoValue) {
    return "—";
  }
  const date = new Date(isoValue);
  if (Number.isNaN(date.getTime())) {
    return isoValue;
  }
  return date.toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export function formatUtcTimestamp(isoValue: string | null): string {
  if (!isoValue) {
    return "Unknown";
  }
  const date = new Date(isoValue);
  if (Number.isNaN(date.getTime())) {
    return isoValue;
  }
  return date.toISOString().replace("T", " ").slice(0, 19) + " UTC";
}
