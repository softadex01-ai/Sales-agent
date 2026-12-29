import React, { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { Product } from "../types";

export function ManualsPage() {
  const [products, setProducts] = useState<Product[]>([]);
  const [name, setName] = useState("");
  const [model, setModel] = useState("");
  const [warrantyMonths, setWarrantyMonths] = useState(12);
  const [selectedProduct, setSelectedProduct] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [manualStatus, setManualStatus] = useState<{ id: string; status: string; packets_count?: number } | null>(null);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  async function loadProducts() {
    const res = await apiFetch("/products");
    if (res.ok) {
      const list: Product[] = await res.json();
      setProducts(list);
      if (!selectedProduct && list.length > 0) setSelectedProduct(list[0].id);
    }
  }

  useEffect(() => {
    loadProducts();
  }, []);

  async function createProduct(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setMsg("");
    const res = await apiFetch("/products", {
      method: "POST",
      body: JSON.stringify({ name, model, warranty_months: Number(warrantyMonths) }),
    });
    if (!res.ok) {
      setError("Could not create product.");
      return;
    }
    const created = await res.json();
    setName("");
    setModel("");
    setMsg(`Product "${created.name}" created.`);
    loadProducts();
  }

  async function uploadManual(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedProduct || !file) return;
    setError("");
    setMsg("");
    const fd = new FormData();
    fd.append("file", file);
    const res = await apiFetch(`/products/${encodeURIComponent(selectedProduct)}/manuals`, {
      method: "POST",
      body: fd,
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      setError(body.detail || "Upload failed. Allowed types: PDF, TXT, DOCX (max 20 MB).");
      return;
    }
    const data = await res.json();
    setManualStatus(data);
    setMsg(`Manual queued (${data.status}). Processing packets in background.`);
    setFile(null);
  }

  return (
    <section aria-labelledby="man-title">
      <div className="page-header">
        <div>
          <h1 id="man-title" className="page-title">Products &amp; Manuals</h1>
          <p className="page-subtitle">Upload PDF, TXT, or DOCX manuals once to split into searchable topic packets.</p>
        </div>
      </div>

      {error && <div className="alert-error" role="alert">{error}</div>}
      {msg && <div className="alert-ok" role="status">{msg}</div>}

      <div className="two-col" style={{ marginBottom: 20 }}>
        <form className="card" onSubmit={createProduct}>
          <h2 className="card-title">Add Product</h2>
          <div className="form-group">
            <label htmlFor="prod-name" className="label">Product Name</label>
            <input id="prod-name" className="input" value={name} onChange={(e) => setName(e.target.value)} required placeholder="Inverter Split AC" />
          </div>
          <div className="form-group">
            <label htmlFor="prod-model" className="label">Model Number</label>
            <input id="prod-model" className="input" value={model} onChange={(e) => setModel(e.target.value)} placeholder="AC-1500" />
          </div>
          <div className="form-group">
            <label htmlFor="prod-war" className="label">Warranty (months)</label>
            <input id="prod-war" className="input tabular" type="number" min={1} max={120} value={warrantyMonths} onChange={(e) => setWarrantyMonths(Number(e.target.value))} />
          </div>
          <button type="submit" className="btn btn-primary">Create Product</button>
        </form>

        <form className="card" onSubmit={uploadManual}>
          <h2 className="card-title">Upload Manual</h2>
          <div className="form-group">
            <label htmlFor="sel-prod" className="label">Product</label>
            <select id="sel-prod" className="select" value={selectedProduct} onChange={(e) => setSelectedProduct(e.target.value)} required>
              <option value="">Select a product</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>{p.name} {p.model ? `(${p.model})` : ""}</option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label htmlFor="manual-file" className="label">Manual File (PDF, TXT, DOCX · max 20 MB)</label>
            <input id="manual-file" className="input" type="file" accept=".pdf,.txt,.docx" onChange={(e) => setFile(e.target.files?.[0] || null)} required />
          </div>
          <button type="submit" className="btn btn-primary" disabled={!selectedProduct || !file}>
            Upload &amp; Process
          </button>
          {manualStatus && (
            <div style={{ marginTop: 14, display: "flex", alignItems: "center", gap: 8 }}>
              <span style={{ fontSize: 13 }}>Latest job:</span>
              <StatusBadge value={manualStatus.status} />
            </div>
          )}
        </form>
      </div>

      <div className="card">
        <h2 className="card-title">Registered Products</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Model</th>
                <th>Category</th>
                <th>Warranty</th>
              </tr>
            </thead>
            <tbody>
              {products.length === 0 ? (
                <tr><td colSpan={4} className="empty-state">No products registered yet.</td></tr>
              ) : (
                products.map((p) => (
                  <tr key={p.id}>
                    <td><strong>{p.name}</strong></td>
                    <td className="tabular">{p.model || "—"}</td>
                    <td>{p.category || "—"}</td>
                    <td className="tabular">{p.warranty_months} mo</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
