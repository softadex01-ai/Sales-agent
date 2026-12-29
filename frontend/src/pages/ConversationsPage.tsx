import React, { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { ChatMessage, ConversationSummary } from "../types";

export function ConversationsPage() {
  const [list, setList] = useState<ConversationSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<(ConversationSummary & { messages: ChatMessage[] }) | null>(null);
  const [channel, setChannel] = useState("");
  const [replyText, setReplyText] = useState("");
  const [error, setError] = useState("");

  async function loadList() {
    const q = channel ? `?channel=${encodeURIComponent(channel)}` : "";
    const res = await apiFetch(`/conversations${q}`);
    if (res.ok) {
      const items: ConversationSummary[] = await res.json();
      setList(items);
      if (!selectedId && items.length > 0) setSelectedId(items[0].id);
    } else {
      setError("Failed to load conversations.");
    }
  }

  async function loadDetail(id: string) {
    const res = await apiFetch(`/conversations/${encodeURIComponent(id)}`);
    if (res.ok) {
      setDetail(await res.json());
    }
  }

  useEffect(() => {
    loadList();
  }, [channel]);

  useEffect(() => {
    if (!selectedId) return;
    loadDetail(selectedId);
    const t = window.setInterval(() => loadDetail(selectedId), 5000);
    return () => window.clearInterval(t);
  }, [selectedId]);

  async function act(action: "takeover" | "handback" | "close") {
    if (!selectedId) return;
    const res = await apiFetch(`/conversations/${encodeURIComponent(selectedId)}/${action}`, {
      method: "POST",
      body: action === "takeover" ? JSON.stringify({ note: "Staff took over from dashboard" }) : undefined,
    });
    if (res.ok) {
      loadDetail(selectedId);
      loadList();
    }
  }

  async function sendReply(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedId || !replyText.trim()) return;
    const res = await apiFetch(`/conversations/${encodeURIComponent(selectedId)}/reply`, {
      method: "POST",
      body: JSON.stringify({ text: replyText.trim() }),
    });
    if (res.ok) {
      setReplyText("");
      loadDetail(selectedId);
    } else {
      setError("Failed to send reply. Make sure you took over the conversation first.");
    }
  }

  return (
    <section aria-labelledby="conv-title">
      <div className="page-header">
        <div>
          <h1 id="conv-title" className="page-title">Conversations</h1>
          <p className="page-subtitle">Live threads with RTL Urdu support, used knowledge packets, and human take-over.</p>
        </div>
        <select
          className="select"
          aria-label="Filter by channel"
          style={{ width: 180 }}
          value={channel}
          onChange={(e) => setChannel(e.target.value)}
        >
          <option value="">All channels</option>
          <option value="whatsapp">WhatsApp</option>
          <option value="email">Email</option>
          <option value="api">API</option>
        </select>
      </div>

      {error && <div className="alert-error" role="alert">{error}</div>}

      <div className="chat-grid">
        <div className="card" style={{ padding: 12 }}>
          {list.length === 0 ? (
            <div className="empty-state">No conversations match this filter.</div>
          ) : (
            list.map((c) => (
              <button
                key={c.id}
                type="button"
                className={`chat-list-item ${selectedId === c.id ? "active" : ""}`}
                onClick={() => setSelectedId(c.id)}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                  <strong style={{ fontSize: 13 }} className="tabular">{c.customer_id.slice(0, 14)}</strong>
                  <StatusBadge value={c.mode} />
                </div>
                <div style={{ display: "flex", gap: 6, marginTop: 6, flexWrap: "wrap" }}>
                  <StatusBadge value={c.channel} />
                  <StatusBadge value={c.sentiment} />
                  {c.escalated && <StatusBadge value="escalated" />}
                </div>
              </button>
            ))
          )}
        </div>

        <div className="card">
          {!detail ? (
            <div className="empty-state">Select a conversation to view the thread.</div>
          ) : (
            <>
              <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                  <strong className="tabular">{detail.customer_id}</strong>
                  <StatusBadge value={detail.mode} />
                  <StatusBadge value={detail.status} />
                </div>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  {detail.mode === "agent" ? (
                    <button type="button" className="btn btn-primary" onClick={() => act("takeover")}>
                      Take Over
                    </button>
                  ) : (
                    <button type="button" className="btn btn-secondary" onClick={() => act("handback")}>
                      Hand Back to AI
                    </button>
                  )}
                  <button type="button" className="btn btn-secondary" onClick={() => act("close")}>
                    Close
                  </button>
                </div>
              </div>

              {detail.handoff_note && (
                <div className="rtl-banner" style={{ marginTop: 12, marginBottom: 0 }}>
                  <strong>Handoff note:</strong> <span dir="auto">{detail.handoff_note}</span>
                </div>
              )}

              <div className="chat-thread" aria-live="polite">
                {detail.messages.length === 0 ? (
                  <div className="empty-state">No messages in this thread yet.</div>
                ) : (
                  detail.messages.map((m) => (
                    <div
                      key={m.id}
                      dir="auto"
                      className={`bubble ${m.role === "user" ? "bubble-user" : "bubble-assistant"}`}
                    >
                      <div>{m.content}</div>
                      <div className="bubble-meta">
                        {m.role}
                        {m.packet_ids_json && m.packet_ids_json !== "[]" ? ` · packets: ${m.packet_ids_json}` : ""}
                      </div>
                    </div>
                  ))
                )}
              </div>

              <form onSubmit={sendReply} style={{ display: "flex", gap: 8 }}>
                <input
                  className="input"
                  dir="auto"
                  aria-label="Staff reply message"
                  placeholder="Write a reply as staff..."
                  value={replyText}
                  onChange={(e) => setReplyText(e.target.value)}
                />
                <button type="submit" className="btn btn-primary">Send</button>
              </form>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
