import {
  DeviceObservation,
  classifyDeviceStatus,
  formatRelativeTime,
} from "../api/dashboard";

interface HealthCheckModalProps {
  device: DeviceObservation;
  inactivityMinutes: number;
  syncedAt: string | null;
  onClose: () => void;
  onOpenMonitor: (device: DeviceObservation) => void;
}

interface HealthRow {
  label: string;
  value: string;
  tone: "ok" | "warn" | "bad" | "muted";
}

export function HealthCheckModal({
  device,
  inactivityMinutes,
  syncedAt,
  onClose,
  onOpenMonitor,
}: HealthCheckModalProps) {
  const statusKind = classifyDeviceStatus(device, inactivityMinutes);

  const connectionRow: HealthRow =
    statusKind === "online"
      ? {
          label: "Connection",
          value: `Recent management update · ${formatRelativeTime(device.last_management_update)}`,
          tone: "ok",
        }
      : statusKind === "semi_active"
        ? {
            label: "Connection",
            value: `Stale update · ${formatRelativeTime(device.last_management_update)}`,
            tone: "warn",
          }
        : statusKind === "inactive"
          ? {
              label: "Connection",
              value: `Inactive · ${formatRelativeTime(device.last_management_update)}`,
              tone: "bad",
            }
          : {
              label: "Connection",
              value: `Last management update unknown (fetched ${formatRelativeTime(device.observed_at)})`,
              tone: "muted",
            };

  const rows: HealthRow[] = [
    connectionRow,
    {
      label: "Operating system",
      value: device.operating_system || "Unknown",
      tone: device.operating_system ? "ok" : "muted",
    },
    {
      label: "Agent version",
      value: device.agent_version || "Unknown",
      tone: device.agent_version ? "ok" : "muted",
    },
    {
      label: "CPU",
      value: "Not reported by read-only API",
      tone: "muted",
    },
    {
      label: "RAM",
      value: "Not reported by read-only API",
      tone: "muted",
    },
    {
      label: "Disk",
      value: "Not reported by read-only API",
      tone: "muted",
    },
    {
      label: "Security",
      value: "Not reported by read-only API",
      tone: "muted",
    },
    {
      label: "Windows updates",
      value: "Not reported by read-only API",
      tone: "muted",
    },
    {
      label: "Single App",
      value: "Not reported by read-only API",
      tone: "muted",
    },
    {
      label: "Receipt printer",
      value: "Not reported by read-only API",
      tone: "muted",
    },
  ];

  const badgeLabel =
    statusKind === "online"
      ? "Healthy"
      : statusKind === "semi_active" || statusKind === "inactive"
        ? "Needs attention"
        : "Limited telemetry";

  const badgeClass =
    statusKind === "online"
      ? "hc-badge-ok"
      : statusKind === "semi_active" || statusKind === "inactive"
        ? "hc-badge-warn"
        : "hc-badge-muted";

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onClick={onClose}
    >
      <div
        className="modal-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="hc-title"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="modal-header">
          <h2 id="hc-title" className="modal-title">
            Health check · {device.name}
          </h2>
          <button
            type="button"
            className="modal-close"
            aria-label="Close health check"
            onClick={onClose}
          >
            ✕
          </button>
        </div>

        <div className="hc-summary-row">
          <span className={`hc-badge ${badgeClass}`}>{badgeLabel}</span>
          <span className="hc-subtitle">
            From the latest observation · checked{" "}
            {formatRelativeTime(syncedAt || device.observed_at)}
          </span>
        </div>

        <ul className="hc-list">
          {rows.map((row) => (
            <li key={row.label} className="hc-row">
              <span className={`hc-icon hc-icon-${row.tone}`} aria-hidden="true">
                {row.tone === "ok"
                  ? "✓"
                  : row.tone === "warn"
                    ? "!"
                    : row.tone === "bad"
                      ? "✗"
                      : "—"}
              </span>
              <span className="hc-label">{row.label}</span>
              <span className={`hc-value hc-value-${row.tone}`}>
                {row.value}
              </span>
            </li>
          ))}
        </ul>

        <div className="modal-footer">
          <button
            type="button"
            className="btn-pill btn-outline"
            onClick={onClose}
          >
            Close
          </button>
          <button
            type="button"
            className="btn-pill btn-primary"
            onClick={() => onOpenMonitor(device)}
          >
            Open Monitor →
          </button>
        </div>
      </div>
    </div>
  );
}
