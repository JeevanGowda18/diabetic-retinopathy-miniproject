export function formatDate(value?: string | null, withTime = true): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
  });
}

export function formatDateShort(value?: string | null): string {
  return formatDate(value, false);
}

export function formatBytes(bytes?: number | null): string {
  if (!bytes || bytes <= 0) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function pct(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

export const CLASS_COLORS = ["#34d399", "#a3e635", "#fbbf24", "#fb923c", "#f43f5e"];
export const CLASS_TONES = ["emerald", "lime", "amber", "orange", "rose"] as const;

export function classTone(cls: number): "success" | "warning" | "danger" | "info" | "neutral" {
  if (cls <= 0) return "success";
  if (cls === 1) return "info";
  if (cls === 2) return "warning";
  return "danger";
}

export function qualityVariant(status: string): "success" | "warning" | "danger" {
  if (status === "good") return "success";
  if (status === "ungradable") return "danger";
  return "warning";
}

export function initials(name?: string | null): string {
  if (!name) return "?";
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join("");
}

export function isValidEmail(email: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email.trim());
}
