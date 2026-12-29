import React, { useState } from "react";
import { apiFetch, setAccessToken } from "./api/client";
import { Sidebar } from "./components/Sidebar";
import { ConversationsPage } from "./pages/ConversationsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { ManualsPage } from "./pages/ManualsPage";
import { AdminCompaniesPage, CustomersPage, SettingsPage, TeamPage } from "./pages/SimplePages";
import { TicketsPage } from "./pages/TicketsPage";
import "./styles/theme.css";
import type { User } from "./types";

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [page, setPage] = useState("dashboard");
  const [navOpen, setNavOpen] = useState(false);

  if (!user) {
    return (
      <LoginPage
        onLogin={(loggedIn) => {
          setUser(loggedIn);
          setPage(loggedIn.role === "super_admin" ? "companies" : "dashboard");
        }}
      />
    );
  }

  const isSuper = user.role === "super_admin";
  const isAdmin = user.role === "company_admin";
  const menus = isSuper
    ? ["companies"]
    : isAdmin
    ? ["dashboard", "conversations", "tickets", "customers", "manuals", "team", "settings"]
    : ["dashboard", "conversations", "tickets", "customers"];

  async function handleLogout() {
    await apiFetch("/auth/logout", { method: "POST" }).catch(() => {});
    setAccessToken(null);
    setUser(null);
  }

  function selectPage(next: string) {
    setPage(next);
    setNavOpen(false);
  }

  return (
    <div className="app-shell">
      <div className="mobile-bar">
        <strong>Support Agent</strong>
        <button type="button" className="btn btn-secondary" onClick={() => setNavOpen((v) => !v)}>
          {navOpen ? "Close menu" : "Menu"}
        </button>
      </div>

      <Sidebar
        user={user}
        menus={menus}
        activePage={page}
        open={navOpen}
        onSelect={selectPage}
        onLogout={handleLogout}
      />

      <main className="main-area" dir="auto">
        {page === "dashboard" && <DashboardPage canUploadManual={isAdmin} onNavigate={selectPage} />}
        {page === "conversations" && <ConversationsPage />}
        {page === "tickets" && <TicketsPage />}
        {page === "customers" && <CustomersPage />}
        {page === "manuals" && isAdmin && <ManualsPage />}
        {page === "team" && isAdmin && <TeamPage />}
        {page === "settings" && isAdmin && <SettingsPage />}
        {page === "companies" && isSuper && <AdminCompaniesPage />}
      </main>
    </div>
  );
}
