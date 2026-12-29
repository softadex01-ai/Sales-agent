import React, { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { Company, Customer, TeamMember } from "../types";

export function CustomersPage() {
  const [rows, setRows] = useState<Customer[]>([]);
  useEffect(() => {
    apiFetch("/customers").then((r) => (r.ok ? r.json() : [])).then(setRows);
  }, []);

  return (
    <section aria-labelledby="cust-title">
      <div className="page-header">
        <div>
          <h1 id="cust-title" className="page-title">Customers</h1>
          <p className="page-subtitle">Profiles linked across WhatsApp and email conversations.</p>
        </div>
      </div>
      <div className="card table-wrap">
        <table>
          <thead><tr><th>External ID</th><th>Name</th><th>Channel</th><th>City</th><th>Phone</th></tr></thead>
          <tbody>
            {rows.length === 0 ? (
              <tr><td colSpan={5} className="empty-state">No customers yet.</td></tr>
            ) : (
              rows.map((c) => (
                <tr key={c.id}>
                  <td className="tabular">{c.external_id}</td>
                  <td>{c.name || "—"}</td>
                  <td><StatusBadge value={c.channel} /></td>
                  <td>{c.city || "—"}</td>
                  <td className="tabular">{c.phone || "—"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function TeamPage() {
  const [rows, setRows] = useState<TeamMember[]>([]);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("team_member");
  const [msg, setMsg] = useState("");

  async function load() {
    const res = await apiFetch("/team");
    if (res.ok) setRows(await res.json());
  }
  useEffect(() => { load(); }, []);

  async function invite(e: React.FormEvent) {
    e.preventDefault();
    const res = await apiFetch("/team/invite", { method: "POST", body: JSON.stringify({ email, role }) });
    if (res.ok) {
      setEmail("");
      setMsg("Invitation created.");
      load();
    }
  }

  return (
    <section aria-labelledby="team-title">
      <div className="page-header">
        <div>
          <h1 id="team-title" className="page-title">Team</h1>
          <p className="page-subtitle">Invite support staff and manage company roles.</p>
        </div>
      </div>
      {msg && <div className="alert-ok" role="status">{msg}</div>}
      <form className="card" style={{ marginBottom: 16, display: "flex", gap: 10, flexWrap: "wrap", alignItems: "end" }} onSubmit={invite}>
        <div style={{ flex: 1, minWidth: 220 }}>
          <label htmlFor="inv-email" className="label">Invite Email</label>
          <input id="inv-email" className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required placeholder="staff@company.com" />
        </div>
        <div style={{ width: 180 }}>
          <label htmlFor="inv-role" className="label">Role</label>
          <select id="inv-role" className="select" value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="team_member">Support Agent</option>
            <option value="company_admin">Company Admin</option>
          </select>
        </div>
        <button type="submit" className="btn btn-primary">Send Invite</button>
      </form>
      <div className="card table-wrap">
        <table>
          <thead><tr><th>Email</th><th>Role</th><th>Status</th></tr></thead>
          <tbody>
            {rows.map((u) => (
              <tr key={u.id}>
                <td>{u.email}</td>
                <td>{u.role.replace(/_/g, " ")}</td>
                <td><StatusBadge value={u.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function SettingsPage() {
  const [persona, setPersona] = useState("");
  const [keywords, setKeywords] = useState("");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    apiFetch("/settings").then((r) => (r.ok ? r.json() : null)).then((d) => {
      if (!d) return;
      setPersona(d.persona || "");
      setKeywords((d.escalation_keywords || []).join(", "));
    });
  }, []);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    const res = await apiFetch("/settings", {
      method: "PATCH",
      body: JSON.stringify({
        persona,
        escalation_keywords: keywords.split(",").map((k) => k.trim()).filter(Boolean),
      }),
    });
    if (res.ok) setMsg("Settings saved.");
  }

  return (
    <section aria-labelledby="set-title">
      <div className="page-header">
        <div>
          <h1 id="set-title" className="page-title">Settings</h1>
          <p className="page-subtitle">Configure agent persona and automatic escalation keywords.</p>
        </div>
      </div>
      {msg && <div className="alert-ok" role="status">{msg}</div>}
      <form className="card" style={{ maxWidth: 640 }} onSubmit={save}>
        <div className="form-group">
          <label htmlFor="persona" className="label">Agent Persona &amp; Tone</label>
          <textarea id="persona" className="textarea" value={persona} onChange={(e) => setPersona(e.target.value)} />
        </div>
        <div className="form-group">
          <label htmlFor="keywords" className="label">Escalation Keywords (comma-separated)</label>
          <input id="keywords" className="input" value={keywords} onChange={(e) => setKeywords(e.target.value)} />
        </div>
        <button type="submit" className="btn btn-primary">Save Settings</button>
      </form>
    </section>
  );
}

export function AdminCompaniesPage() {
  const [rows, setRows] = useState<Company[]>([]);
  async function load() {
    const res = await apiFetch("/admin/companies");
    if (res.ok) setRows(await res.json());
  }
  useEffect(() => { load(); }, []);

  async function toggle(c: Company) {
    const action = c.status === "active" ? "suspend" : "activate";
    await apiFetch(`/admin/companies/${encodeURIComponent(c.id)}/${action}`, { method: "POST" });
    load();
  }

  return (
    <section aria-labelledby="admin-co-title">
      <div className="page-header">
        <div>
          <h1 id="admin-co-title" className="page-title">Platform Companies</h1>
          <p className="page-subtitle">Manage tenant status and daily token budgets.</p>
        </div>
      </div>
      <div className="card table-wrap">
        <table>
          <thead><tr><th>Company</th><th>Slug</th><th>Status</th><th>Daily Budget</th><th>Action</th></tr></thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.id}>
                <td><strong>{c.name}</strong></td>
                <td className="tabular">{c.slug}</td>
                <td><StatusBadge value={c.status} /></td>
                <td className="tabular">{c.daily_token_budget ?? "—"}</td>
                <td>
                  <button type="button" className={c.status === "active" ? "btn btn-danger" : "btn btn-primary"} onClick={() => toggle(c)}>
                    {c.status === "active" ? "Suspend" : "Activate"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
