import React from "react";

type Variant = "green" | "amber" | "red" | "blue" | "neutral";

function variantFor(value: string): Variant {
  const v = value.toLowerCase();
  if (["resolved", "closed", "active", "in_warranty", "positive", "done"].includes(v)) return "green";
  if (["escalated", "pending", "neutral", "queued", "processing", "unknown"].includes(v)) return "amber";
  if (["angry", "suspended", "cancelled", "out_of_warranty", "failed", "urgent"].includes(v)) return "red";
  if (["in_progress", "assigned", "technician_scheduled", "human", "open"].includes(v)) return "blue";
  return "neutral";
}

export function StatusBadge({ value }: { value: string }) {
  const label = value.replace(/_/g, " ");
  return <span className={`badge badge-${variantFor(value)}`}>{label}</span>;
}
