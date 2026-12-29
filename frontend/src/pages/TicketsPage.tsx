import React, { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { TicketSummary } from "../types";

const STATUS_OPTIONS = ["open", "assigned", "technician_scheduled", "in_progress", "resolved", "closed", "cancelled"];

export function TicketsPage() {
  const [tickets, setTickets] = useState<TicketSummary[]>([]);
  const [filter, setFilter] = useState("");
  const [note, setNote] = useState("");
  const [selected, setSelected] = useState<number | null>(null);
  const [feedback, setFeedback] = useState("");
  const [error, setError] = useState("");

  async function load() {
    setError("");
    const q = filter ? `?status=${encodeURIComponent(filter)}` : "";
    const res = await apiFetch(`/tickets${q}`);
    if (res.ok) {
      setTickets(await res.json());
    } else {
      setError("Failed to load tickets.");
    }
  }

  useEffect(() => {
    load();
  }, [filter]);

  async function changeStatus(id: number, status: string) {
    setError("");
    setFeedback("");
    const res = await apiFetch(`/tickets/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status, note: "Updated from dashboard" }),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      setError(body.detail || "Status transition not allowed.");
      return;
    }
    setFeedback(`Ticket #${id} updated to ${status.replace(/_/g, " ")}.`);
    load();
  }

  async function addNote(e: React.FormEvent) {
    e.preventDefault();
    if (!selected || !note.trim()) return;
    const res = await apiFetch(`/tickets/${selected}/notes`, {
      method: "POST",
      body: JSON.stringify({ note: note.trim() }),
    });
    if (res.ok) {
      setNote("");
      setFeedback(`Note added to ticket #${selected}.`);
    } else {
      setError("Failed to add note.");
    }
  }

  return (
    <section aria-labelledby="tix-title">
      <div className="page-header">
        <div>
          <h1 id="tix-title" className="page-title">Tickets</h1>
          <p className="page-subtitle">Manage warranty claims, service visits, and escalations with strict status flows.</p>
        </div>
        <select
          className="select"
          aria-label="Filter tickets by status"
          style={{ width: 200 }}
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          <option value="">All statuses</option>
          {STATUS_OPTIONS.map((s) => (
            <option key={s} value={s}>{s.replace(/_/g, " ")}</option>
          ))}
        </select>
      </div>

      {error && <div className="alert-error" role="alert">{error}</div>}
      {feedback && <div className="alert-ok" role="status">{feedback}</div>}

      <div className="card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Ticket</th>
                <th>Customer</th>
                <th>Problem Summary</th>
                <th>Warranty</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {tickets.length === 0 ? (
                <tr>
                  <td colSpan={6} className="empty-state">No tickets found.</td>
                </tr>
              ) : (
                tickets.map((t) => (
                  <tr key={t.id}>
                    <td className="tabular"><strong>{t.ticket_number || `#${t.id}`}</strong></td>
                    <td className="tabular">{t.customer}</td>
                    <td dir="auto" style={{ maxWidth: 320 }}>{t.summary}</td>
                    <td><StatusBadge value={t.warranty_status || "unknown"} /></td>
                    <td><StatusBadge value={t.status} /></td>
                    <td>
                      <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                        <select
                          className="select"
                          aria-label={`Change status for ticket ${t.id}`}
                          style={{ width: 170 }}
                          value={t.status}
                          onChange={(e) => changeStatus(t.id, e.target.value)}
                        >
                          {STATUS_OPTIONS.map((s) => (
                            <option key={s} value={s}>{s.replace(/_/g, " ")}</option>
                          ))}
                        </select>
                        <button type="button" className="btn btn-secondary" onClick={() => setSelected(t.id)}>
                          Note
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {selected && (
        <form className="card" style={{ marginTop: 16 }} onSubmit={addNote}>
          <h2 className="card-title">Add internal note to ticket #{selected}</h2>
          <textarea
            className="textarea"
            aria-label="Internal note"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Write internal diagnostic or technician dispatch notes..."
          />
          <div style={{ display: "flex", gap: 8, marginTop: 10 }}>
            <button type="submit" className="btn btn-primary">Save Note</button>
            <button type="button" className="btn btn-secondary" onClick={() => setSelected(null)}>Cancel</button>
          </div>
        </form>
      )}
    </section>
  );
}
