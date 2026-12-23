import { useEffect, useState } from "react";
import {
  DeviceObservation,
  HistoryRecord,
  fetchDeviceHistory,
  formatUtcTimestamp,
} from "../api/dashboard";

interface DeviceMonitorModalProps {
  device: DeviceObservation;
  onClose: () => void;
}

export function DeviceMonitorModal({
  device,
  onClose,
}: DeviceMonitorModalProps) {
  const [history, setHistory] = useState<HistoryRecord[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string>("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    fetchDeviceHistory(device.name)
      .then((records) => {
        if (active) setHistory(records);
      })
      .catch(() => {
        if (active) setError("Could not load observation history.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [device.name]);

  return (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <div
        className="modal-dialog modal-dialog-wide"
        role="dialog"
        aria-modal="true"
        aria-labelledby="monitor-title"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="modal-header">
          <div>
            <p className="monitor-breadcrumb">Device Monitor · Read-only</p>
            <h2 id="monitor-title" className="modal-title">
              {device.name}
            </h2>
          </div>
          <button
            type="button"
            className="modal-close"
            aria-label="Close device monitor"
            onClick={onClose}
          >
            ✕
          </button>
        </div>

        <div className="monitor-meta-grid">
          <div className="monitor-meta-card">
            <span className="meta-label">Provider Device ID</span>
            <span className="meta-value">{device.device_id}</span>
          </div>
          <div className="monitor-meta-card">
            <span className="meta-label">Environment</span>
            <span className="meta-value">
              {device.environment || "Unknown"}
            </span>
          </div>
          <div className="monitor-meta-card">
            <span className="meta-label">Model</span>
            <span className="meta-value">{device.model || "Unknown"}</span>
          </div>
          <div className="monitor-meta-card">
            <span className="meta-label">OS / Agent</span>
            <span className="meta-value">
              {device.operating_system || "Unknown"} ·{" "}
              {device.agent_version || "Unknown"}
            </span>
          </div>
        </div>

        <h3 className="monitor-section-title">Recent Observations (up to 20)</h3>
        {loading ? (
          <p className="monitor-state">Loading observation history…</p>
        ) : error ? (
          <p className="monitor-state monitor-error">{error}</p>
        ) : history.length === 0 ? (
          <p className="monitor-state">No observations recorded yet.</p>
        ) : (
          <div className="monitor-table-wrap">
            <table className="monitor-table">
              <thead>
                <tr>
                  <th>Environment</th>
                  <th>Model</th>
                  <th>OS</th>
                  <th>Agent</th>
                  <th>Last management update</th>
                  <th>Observed at</th>
                </tr>
              </thead>
              <tbody>
                {history.map((item, idx) => (
                  <tr key={`${item.observed_at}-${idx}`}>
                    <td>{item.environment || "Unknown"}</td>
                    <td>{item.model || "Unknown"}</td>
                    <td>{item.operating_system || "Unknown"}</td>
                    <td>{item.agent_version || "Unknown"}</td>
                    <td>{formatUtcTimestamp(item.last_management_update)}</td>
                    <td>{formatUtcTimestamp(item.observed_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="modal-footer">
          <a
            href={`/api/devices/${encodeURIComponent(device.name)}`}
            target="_blank"
            rel="noreferrer"
            className="btn-pill btn-outline"
          >
            View JSON ↗
          </a>
          <button
            type="button"
            className="btn-pill btn-primary"
            onClick={onClose}
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
