import type { S } from "@/i18n/translations";

/**
 * Stage 4 — the six doctor-review workflow states.
 *
 * The exact same names are used in the patient record, the screening
 * history, the review workspace and the PDF report, so a reviewer never
 * meets two different labels for the same state.
 */
export const REVIEW_STATUS_KEYS = [
  "pending",
  "in_progress",
  "confirmed",
  "modified",
  "rejected",
  "recapture_required",
] as const;

export type ReviewStatusKey = (typeof REVIEW_STATUS_KEYS)[number];

/** True when a doctor has actually acted on the screening. */
export const DECIDED_REVIEW_STATUSES: ReviewStatusKey[] = [
  "confirmed",
  "modified",
  "rejected",
  "recapture_required",
];

export function isDecidedStatus(status?: string | null): boolean {
  return !!status && (DECIDED_REVIEW_STATUSES as string[]).includes(status);
}

/**
 * Resolve a review-status label from the i18n tree.
 * Falls back to a readable English label when a translation is missing.
 */
export function reviewStatusLabel(t: any, status?: string | null): string {
  const key = (status ?? "pending") as ReviewStatusKey;
  const node = t?.review?.statuses?.[key];
  if (typeof node === "string") return node;
  const fallback: Record<string, string> = {
    pending: "Pending Doctor Review",
    in_progress: "Under Review",
    confirmed: "Confirmed by Doctor",
    modified: "Modified by Doctor",
    rejected: "Rejected by Doctor",
    recapture_required: "Recapture Required",
  };
  return fallback[key] ?? "Pending Doctor Review";
}

/** Short description shown under the status badge. */
export function reviewStatusHint(t: any, status?: string | null): string {
  const key = (status ?? "pending") as ReviewStatusKey;
  const node = t?.review?.hints?.[key];
  if (typeof node === "string") return node;
  return "";
}

/** Statuses a doctor may choose from when recording a decision. */
export const REVIEW_DECISIONS: Array<{
  value: "confirmed" | "modified" | "rejected" | "recapture_required";
  labelKey: string;
}> = [
  { value: "confirmed", labelKey: "confirm" },
  { value: "modified", labelKey: "modify" },
  { value: "rejected", labelKey: "reject" },
  { value: "recapture_required", labelKey: "recapture" },
];

export type { S };
