import React from "react";
import type { User } from "../types";

const LABELS: Record<string, string> = {
  dashboard: "Dashboard",
  conversations: "Conversations",
  tickets: "Tickets",
  customers: "Customers",
  manuals: "Products & Manuals",
  team: "Team",
  settings: "Settings",
  companies: "Companies",
  plans: "Plans",
  usage: "Usage",
};

const ROLE_LABELS: Record<string, string> = {
  super_admin: "Super Admin",
  company_admin: "Company Admin",
  team_member: "Support Agent",
};

export function Sidebar({
  user,
  menus,
  activePage,
  open,
  onSelect,
  onLogout,
}: {
  user: User;
  menus: string[];
  activePage: string;
  open: boolean;
  onSelect: (page: string) => void;
  onLogout: () => void;
}) {
  return (
    <aside className={`sidebar ${open ? "open" : ""}`} aria-label="Primary navigation">
      <div className="brand-row">
        <div className="brand-mark" aria-hidden="true">SA</div>
        <div>
          <div className="brand-name">Support Agent</div>
          <span className="role-pill">{ROLE_LABELS[user.role] || user.role}</span>
        </div>
      </div>

      <nav className="nav-list">
        {menus.map((key) => (
          <button
            key={key}
            type="button"
            className={`nav-btn ${activePage === key ? "active" : ""}`}
            aria-current={activePage === key ? "page" : undefined}
            onClick={() => onSelect(key)}
          >
            {LABELS[key] || key}
          </button>
        ))}
      </nav>

      <div className="sidebar-footer">
        <div className="user-email" title={user.email}>{user.email}</div>
        <button type="button" className="btn btn-secondary" style={{ width: "100%" }} onClick={onLogout}>
          Sign out
        </button>
      </div>
    </aside>
  );
}
