import axios, { AxiosError } from "axios";

const API_BASE = (import.meta.env.VITE_API_BASE as string) || "/api";
export const TOKEN_KEY = "drv_access_token";

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage may be blocked; the app still works for the current page */
  }
}

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 120_000,
  headers: { Accept: "application/json" },
});

api.interceptors.request.use((config) => {
  const token = getToken();
  if (token) {
    config.headers = config.headers || {};
    (config.headers as Record<string, string>)["Authorization"] = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err: AxiosError) => {
    const url = err.config?.url || "";
    const isAuthCall = url.includes("/auth/login") || url.includes("/auth/bootstrap-admin");
    if (err.response?.status === 401 && !isAuthCall) {
      setToken(null);
      if (!window.location.pathname.startsWith("/login")) {
        const next = encodeURIComponent(window.location.pathname + window.location.search);
        window.location.assign(`/login?next=${next}`);
      }
    }
    return Promise.reject(err);
  },
);

export function apiErrorMessage(err: unknown, fallback = "Something went wrong"): string {
  const e = err as AxiosError<any>;
  const data = e?.response?.data;
  const details = data?.details?.errors;
  const msg = (Array.isArray(details) && details.join(" ")) || data?.message || e?.message || fallback;
  return String(msg).slice(0, 600);
}

// ---------------- Backend health / readiness ----------------

/** Backend base URL (same as API_BASE, used for direct health checks). */
export const BACKEND_BASE = API_BASE;

/**
 * Check if the backend process is alive.
 * Returns true if /api/health returns 2xx with status "ok".
 * Does NOT require database connectivity - the backend can be
 * available even if the DB or AI model is temporarily down.
 */
export async function checkBackendHealth(timeoutMs: number = 3000): Promise<boolean> {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    const res = await fetch(`${API_BASE}/health`, {
      method: "GET",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
    clearTimeout(timer);
    if (!res.ok) return false;
    const body = (await res.json()) as { status?: string };
    return body.status === "ok";
  } catch {
    return false;
  }
}

/**
 * Check if the backend is fully ready (database + AI model available).
 * Returns true if /api/ready returns 2xx with status "ready".
 */
export async function checkBackendReady(timeoutMs: number = 3000): Promise<boolean> {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    const res = await fetch(`${API_BASE}/health/ready`, {
      method: "GET",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
    clearTimeout(timer);
    if (!res.ok) return false;
    const body = (await res.json()) as { status?: string };
    return body.status === "ready";
  } catch {
    return false;
  }
}

/**
 * Wait for the backend to become healthy, retrying with exponential backoff.
 * Resolves true when healthy, false after maxAttempts exhausted.
 * Never throws - always returns a boolean.
 */
export async function waitForBackend({
  maxAttempts = 40,
  baseDelayMs = 1000,
  maxDelayMs = 10000,
  onAttempt,
}: {
  maxAttempts?: number;
  baseDelayMs?: number;
  maxDelayMs?: number;
  onAttempt?: (attempt: number, ready: boolean, delayMs: number) => void;
} = {}): Promise<boolean> {
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const ready = await checkBackendHealth();
    const delayMs = Math.min(baseDelayMs * Math.pow(1.5, attempt - 1), maxDelayMs);
    onAttempt?.(attempt, ready, delayMs);
    if (ready) return true;
    if (attempt < maxAttempts) {
      await new Promise((r) => setTimeout(r, delayMs));
    }
  }
  return false;
}

/**
 * Wait for the backend to become fully ready (DB + AI model).
 * Same retry behavior as waitForBackend but checks /api/ready.
 */
export async function waitForBackendReady({
  maxAttempts = 40,
  baseDelayMs = 1000,
  maxDelayMs = 10000,
  onAttempt,
}: {
  maxAttempts?: number;
  baseDelayMs?: number;
  maxDelayMs?: number;
  onAttempt?: (attempt: number, ready: boolean, delayMs: number) => void;
} = {}): Promise<boolean> {
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const ready = await checkBackendReady();
    const delayMs = Math.min(baseDelayMs * Math.pow(1.5, attempt - 1), maxDelayMs);
    onAttempt?.(attempt, ready, delayMs);
    if (ready) return true;
    if (attempt < maxAttempts) {
      await new Promise((r) => setTimeout(r, delayMs));
    }
  }
  return false;
}

/**
 * Sleep helper.
 */
export function sleep(ms: number): Promise<void> {
  return new Promise((r) => setTimeout(r, ms));
}

/** Authenticated binary fetch (uploads, Grad-CAM images and PDFs are protected). */
export async function fetchBlob(path: string): Promise<Blob> {
  // Static patient assets live at /static/... (outside the /api baseURL) but
  // still require the bearer token, so they must bypass the API baseURL.
  if (path.startsWith("/static/")) {
    const token = getToken();
    const res = await axios.get(path, {
      responseType: "blob",
      timeout: 120_000,
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    return res.data as Blob;
  }
  const clean = path.startsWith("/api/") ? path.slice(4) : path;
  const res = await api.get(clean, { responseType: "blob" });
  return res.data as Blob;
}

export async function downloadFile(path: string, filename: string) {
  const blob = await fetchBlob(path);
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

export async function openPdf(path: string) {
  // Open the tab synchronously so popup blockers see a real user gesture,
  // then point it at the authenticated blob once the download completes.
  const win = window.open("", "_blank");
  if (win) {
    try {
      win.document.title = "Loading report…";
      win.document.body.innerHTML =
        '<p style="font-family:system-ui,sans-serif;padding:24px;color:#334155">Loading report…</p>';
    } catch {
      /* cross-origin about:blank in some browsers; ignore */
    }
  }
  try {
    const blob = await fetchBlob(path);
    const url = URL.createObjectURL(blob);
    if (win && !win.closed) {
      win.location.href = url;
    } else {
      const a = document.createElement("a");
      a.href = url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      document.body.appendChild(a);
      a.click();
      a.remove();
    }
    setTimeout(() => URL.revokeObjectURL(url), 300_000);
  } catch (err) {
    if (win && !win.closed) win.close();
    throw err;
  }
}

export type ApiResp<T> = { code: string; message?: string; data?: T; details?: any };

// ---------------- Auth ----------------
export const authApi = {
  login: (email: string, password: string) => api.post<ApiResp<any>>("/auth/login", { email, password }),
  logout: () => api.post("/auth/logout"),
  me: () => api.get<ApiResp<any>>("/auth/me"),
  changePassword: (currentPassword: string, newPassword: string) =>
    api.post("/auth/change-password", { currentPassword, newPassword, confirmPassword: newPassword }),
  signup: (data: {
    name: string;
    email: string;
    password: string;
    confirmPassword: string;
    role: string;
    phone?: string;
  }) => api.post<ApiResp<any>>("/auth/signup", data),
};

// ---------------- Patients ----------------
export const patientsApi = {
  list: (params: Record<string, unknown> = {}) => api.get<ApiResp<any>>("/patients", { params }),
  get: (id: number) => api.get<ApiResp<any>>(`/patients/${id}`),
  create: (data: any) => api.post<ApiResp<any>>("/patients", data),
  update: (id: number, data: any) => api.put<ApiResp<any>>(`/patients/${id}`, data),
  remove: (id: number) => api.delete<ApiResp<any>>(`/patients/${id}`),
  history: (id: number) => api.get<ApiResp<any>>(`/patients/${id}/screenings`),
  screeningHistory: (id: number) => api.get<ApiResp<any>>(`/patients/${id}/history`),
  doctors: () => api.get<ApiResp<any>>("/patients/doctors"),
};

// ---------------- Screenings ----------------
export const screeningsApi = {
  upload: (form: FormData) =>
    api.post<ApiResp<any>>("/screenings/upload", form, {
      headers: { "Content-Type": "multipart/form-data" },
    }),
  start: (data: {
    patientId: number;
    imagePath: string;
    width?: number;
    height?: number;
    runAI?: boolean;
  }) => api.post<ApiResp<any>>("/screenings/start", data),
  get: (id: number) => api.get<ApiResp<any>>(`/screenings/${id}`),
  prediction: (id: number) => api.get<ApiResp<any>>(`/screenings/${id}/prediction`),
  list: (params: Record<string, unknown> = {}) => api.get<ApiResp<any>>("/screenings/list", { params }),
  review: (id: number, data: any) => api.post<ApiResp<any>>(`/screenings/${id}/review`, data),
  referral: (id: number) => api.post<ApiResp<any>>(`/screenings/${id}/referral`, {}),
};

// ---------------- Doctor review (Stage 4) ----------------
export type ReviewDecision = "confirmed" | "modified" | "rejected" | "recapture_required";

export const reviewApi = {
  queue: (params: Record<string, unknown> = {}) =>
    api.get<ApiResp<any>>("/review/queue", { params }),
  get: (id: number) => api.get<ApiResp<any>>(`/review/${id}`),
  start: (id: number) => api.post<ApiResp<any>>(`/review/${id}/start`, {}),
  submit: (id: number, data: any) => api.post<ApiResp<any>>(`/review/${id}/submit`, data),
  guidance: (id: number) => api.get<ApiResp<any>>(`/review/${id}/guidance`),
  saveGuidance: (id: number, data: any) => api.post<ApiResp<any>>(`/review/${id}/guidance`, data),
  history: (id: number) => api.get<ApiResp<any>>(`/review/${id}/history`),
};

// ---------------- Patient guidance / education (Section 10) ----------------
export const guidanceApi = {
  content: () => api.get<ApiResp<any>>("/guidance/content"),
  forScreening: (id: number) => api.get<ApiResp<any>>(`/guidance/${id}`),
  patientSummary: (id: number) => api.get<ApiResp<any>>(`/guidance/${id}/patient-summary`),
  record: (id: number) => api.get<ApiResp<any>>(`/guidance/${id}/record`),
  saveRecord: (id: number, data: any) => api.post<ApiResp<any>>(`/guidance/${id}/record`, data),
};

// ---------------- Reports ----------------
export const reportsApi = {
  generate: (screeningId: number) => api.post<ApiResp<any>>("/reports/generate", { screeningId }),
  list: (params: Record<string, unknown> = {}) => api.get<ApiResp<any>>("/reports/list", { params }),
  email: (id: number, recipient: string) => api.post<ApiResp<any>>(`/reports/${id}/email`, { recipient }),
  emailLogs: (params: Record<string, unknown> = {}) => api.get<ApiResp<any>>("/reports/email-logs", { params }),
  download: (id: number) => `/api/reports/${id}/download`,
  preview: (id: number) => `/api/reports/${id}/preview`,
};

// ---------------- Notifications ----------------
export const notificationsApi = {
  list: (params: Record<string, unknown> = {}) =>
    api.get<ApiResp<any>>("/notifications", { params }),
  unreadCount: () => api.get<ApiResp<any>>("/notifications/unread-count"),
  markRead: (id: number) => api.post<ApiResp<any>>(`/notifications/${id}/read`, {}),
  markAllRead: () => api.post<ApiResp<any>>("/notifications/read-all", {}),
};

// ---------------- Admin / system ----------------
export const adminApi = {
  dashboard: () => api.get<ApiResp<any>>("/admin/dashboard"),
  users: () => api.get<ApiResp<any>>("/admin/users"),
  createUser: (data: any) => api.post<ApiResp<any>>("/admin/users", data),
  updateUser: (id: number, data: any) => api.put<ApiResp<any>>(`/admin/users/${id}`, data),
  deactivateUser: (id: number) => api.post<ApiResp<any>>(`/admin/users/${id}/deactivate`),
  activity: () => api.get<ApiResp<any>>("/admin/activity"),
  settings: () => api.get<ApiResp<any>>("/admin/settings"),
  modelInfo: () => api.get<ApiResp<any>>("/admin/model-info"),
  modelEvaluation: () => api.get<ApiResp<any>>("/admin/model-evaluation"),
  health: () => api.get<ApiResp<any>>("/admin/health"),
};

// ---------------- Languages / Voice Assistant ----------------
export const languagesApi = {
  list: () => api.get<ApiResp<any>>("/languages"),
  get: (code: string) => api.get<ApiResp<any>>(`/languages/${code}`),
  ui: (code: string) => api.get<ApiResp<any>>(`/languages/${code}/ui`),
  medical: (code: string) => api.get<ApiResp<any>>(`/languages/${code}/medical`),
  intent: (code: string) => api.get<ApiResp<any>>(`/languages/${code}/intent`),
};

export const voiceApi = {
  asr: (data: { audioPath: string; languageCode: string }) =>
    api.post<ApiResp<any>>("/voice/asr", data),
  tts: (data: { text: string; languageCode: string }) =>
    api.post<ApiResp<any>>("/voice/tts", data),
  intent: (data: { text: string; languageCode: string }) =>
    api.post<ApiResp<any>>("/voice/intent", data),
  process: (data: {
    audioPath: string;
    languageCode: string;
    generateTTS?: boolean;
  }) => api.post<ApiResp<any>>("/voice/process", data),
};

export default api;
