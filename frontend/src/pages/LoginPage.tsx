import React, { useState } from "react";
import { apiFetch, setAccessToken } from "../api/client";
import type { User } from "../types";

export function LoginPage({ onLogin }: { onLogin: (user: User) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await apiFetch("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      if (!res.ok) {
        setError(res.status === 423 ? "Account temporarily locked. Try again later." : "Invalid email or password.");
        return;
      }
      const data = await res.json();
      setAccessToken(data.access_token);
      onLogin(data.user);
    } catch {
      setError("Could not reach the server. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="login-shell">
      <section className="login-card" aria-labelledby="login-heading">
        <div className="brand-row" style={{ borderBottom: "none", padding: 0, marginBottom: 20 }}>
          <div className="brand-mark" aria-hidden="true">SA</div>
          <div>
            <h1 id="login-heading" style={{ margin: 0, fontSize: 20, fontWeight: 600 }}>Support Agent SaaS</h1>
            <p style={{ margin: 0, fontSize: 13, color: "var(--text-secondary)" }}>Sign in to your operations dashboard</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} noValidate>
          <div className="form-group">
            <label htmlFor="login-email" className="label">Work email</label>
            <input
              id="login-email"
              className="input"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              placeholder="admin@company.com"
            />
          </div>

          <div className="form-group">
            <label htmlFor="login-password" className="label">Password</label>
            <input
              id="login-password"
              className="input"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              placeholder="Enter your password"
            />
          </div>

          {error && (
            <div className="alert-error" role="alert">
              {error}
            </div>
          )}

          <button type="submit" className="btn btn-primary" style={{ width: "100%" }} disabled={loading}>
            {loading ? "Signing in..." : "Sign in"}
          </button>
        </form>
      </section>
    </main>
  );
}
