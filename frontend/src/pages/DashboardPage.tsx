import React, { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { Analytics, ConversationSummary } from "../types";

const STATUS_COLORS: Record<string, string> = {
  resolved: "#15803d",
  closed: "#15803d",
  open: "#0f766e",
  assigned: "#1d4ed8",
  technician_scheduled: "#1d4ed8",
  in_progress: "#1d4ed8",
  cancelled: "#b91c1c",
};

export function DashboardPage({
  canUploadManual,
  onNavigate,
}: {
  canUploadManual: boolean;
  onNavigate: (page: string) => void;
}) {
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [convos, setConvos] = useState<ConversationSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setError("");
    try {
      const [aRes, cRes] = await Promise.all([apiFetch("/analytics"), apiFetch("/conversations")]);
      if (!aRes.ok || !cRes.ok) {
        setError("Failed to load live dashboard metrics.");
        return;
      }
      setAnalytics(await aRes.json());
      setConvos((await cRes.json()).slice(0, 6));
    } catch {
      setError("Network error while loading dashboard.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
    const t = window.setInterval(load, 10000);
    return () => window.clearInterval(t);
  }, []);

  const totalTickets = analytics
    ? Object.values(analytics.tickets_by_status).reduce((a, b) => a + b, 0)
    : 0;
  const openTickets = analytics
    ? Object.entries(analytics.tickets_by_status)
        .filter(([k]) => !["resolved", "closed", "cancelled"].includes(k))
        .reduce((a, [, v]) => a + v, 0)
    : 0;

  return (
    <section aria-labelledby="dash-title">
      <div className="page-header">
        <div>
          <h1 id="dash-title" className="page-title">Operations Overview</h1>
          <p className="page-subtitle">Live support volume, AI auto-resolution, and ticket health.</p>
        </div>
        {canUploadManual && (
          <button type="button" className="btn btn-primary" onClick={() => onNavigate("manuals")}>
            Upload Manual
          </button>
        )}
      </div>

      <div className="rtl-banner" role="status">
        <strong>Live Urdu &amp; English RTL Support Active</strong>
        <span>Messages automatically detect script direction and escape all customer text safely.</span>
      </div>

      {error && <div className="alert-error" role="alert">{error}</div>}

      <div className="kpi-grid">
        <div className="card">
          <div className="kpi-label">Total Conversations</div>
          <div className="kpi-value tabular">{loading ? "—" : analytics?.conversations_total ?? 0}</div>
          <div className="kpi-meta">Across WhatsApp &amp; Email</div>
        </div>
        <div className="card">
          <div className="kpi-label">Auto-Resolved Rate</div>
          <div className="kpi-value tabular">{loading ? "—" : `${analytics?.auto_resolved_percent ?? 0}%`}</div>
          <div className="kpi-meta">Resolved without escalation</div>
        </div>
        <div className="card">
          <div className="kpi-label">Open Tickets</div>
          <div className="kpi-value tabular">{loading ? "—" : openTickets}</div>
          <div className="kpi-meta tabular">{totalTickets} total tickets</div>
        </div>
        <div className="card">
          <div className="kpi-label">Escalations</div>
          <div className="kpi-value tabular">{loading ? "—" : analytics?.escalations ?? 0}</div>
          <div className="kpi-meta tabular">{analytics?.total_tokens ?? 0} tokens used</div>
        </div>
      </div>

      <div className="two-col">
        <div className="card">
          <h2 className="card-title">Tickets by Status</h2>
          {totalTickets === 0 ? (
            <div className="empty-state">No tickets recorded yet.</div>
          ) : (
            Object.entries(analytics?.tickets_by_status || {}).map(([status, count]) => {
              const pct = totalTickets ? Math.round((count / totalTickets) * 100) : 0;
              return (
                <div className="bar-row" key={status}>
                  <div className="bar-meta">
                    <span style={{ textTransform: "capitalize" }}>{status.replace(/_/g, " ")}</span>
                    <span className="tabular">{count} ({pct}%)</span>
                  </div>
                  <div className="bar-track" aria-hidden="true">
                    <div
                      className="bar-fill"
                      style={{ width: `${pct}%`, background: STATUS_COLORS[status] || "#0f766e" }}
                    />
                  </div>
                </div>
              );
            })
          )}
        </div>

        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
            <h2 className="card-title" style={{ margin: 0 }}>Recent Conversations</h2>
            <button type="button" className="btn btn-secondary" onClick={() => onNavigate("conversations")}>
              View all
            </button>
          </div>
          {convos.length === 0 ? (
            <div className="empty-state">No conversations yet.</div>
          ) : (
            convos.map((c) => (
              <div
                key={c.id}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: 12,
                  padding: "10px 0",
                  borderBottom: "1px solid var(--border)",
                }}
              >
                <div style={{ minWidth: 0 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                    <strong style={{ fontSize: 13 }} className="tabular">{c.customer_id.slice(0, 12)}</strong>
                    <StatusBadge value={c.channel} />
                    <StatusBadge value={c.sentiment} />
                    {c.escalated && <StatusBadge value="escalated" />}
                  </div>
                  {c.handoff_note && (
                    <div dir="auto" style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 4 }}>
                      {c.handoff_note}
                    </div>
                  )}
                </div>
                <button type="button" className="btn btn-secondary" onClick={() => onNavigate("conversations")}>
                  Open
                </button>
              </div>
            ))
          )}
        </div>
      </div>
    </section>
  );
}
