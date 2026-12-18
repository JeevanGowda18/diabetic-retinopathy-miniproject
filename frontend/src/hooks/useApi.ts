import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  adminApi,
  guidanceApi,
  notificationsApi,
  patientsApi,
  reportsApi,
  reviewApi,
  screeningsApi,
} from "@/api/client";

export type PatientRow = {
  id: number;
  patientId: string;
  name: string;
  age: number | null;
  gender: string | null;
  phone: string | null;
  email: string | null;
  address: string | null;
  doctorId: number | null;
  createdAt: string;
  screeningsCount?: number;
};

export type ScreeningRow = {
  id: number;
  screeningId: string;
  patientId: number;
  patientCode?: string | null;
  patientName?: string | null;
  screeningDate: string;
  status: string;
  reviewStatus: string;
  reviewedBy: number | null;
  reviewedAt?: string | null;
  imageFilename: string | null;
  imageUrl: string | null;
  imageWidth: number | null;
  imageHeight: number | null;
  gradcamPath: string | null;
  gradcamHeatmapPath?: string | null;
  gradcamExplanation?: string | null;
  hasGradcam: boolean;
  enhancedImageUrl?: string | null;
  hasEnhancedImage?: boolean;
  prediction?: { predictedClass: number; classLabel: string; confidence: number } | null;
};

/** Stage 4 — the six doctor-review workflow states. */
export type ReviewStatus =
  | "pending"
  | "in_progress"
  | "confirmed"
  | "modified"
  | "rejected"
  | "recapture_required";

export type DoctorReviewRow = {
  id: number;
  screeningId: number;
  doctorId: number;
  doctorName: string | null;
  status: string;
  observations: string | null;
  referralInitiated: boolean;
  referralRecordedBy: number | null;
  referralDate: string | null;
  clinicalAssessment: string | null;
  doctorGrade: number | null;
  doctorGradeLabel: string | null;
  aiGradeConfirmed: boolean;
  reviewNotes: string | null;
  recaptureReason: string | null;
  startedReviewAt: string | null;
  decidedAt: string | null;
  createdAt: string | null;
  updatedAt: string | null;
};

export type TreatmentGuidanceRow = {
  id: number;
  screeningId: number;
  doctorId: number;
  doctorName: string | null;
  clinicalAssessment: string | null;
  recommendedNextSteps: string | null;
  followUpInstructions: string | null;
  referralRecommended: boolean;
  referralNotes: string | null;
  followUpDate: string | null;
  treatmentPlan: string | null;
  approvedBy: number | null;
  approvedByName: string | null;
  approvedAt: string | null;
  createdAt: string | null;
  updatedAt: string | null;
};

export type GuidanceRecordRow = {
  id: number;
  screeningId: number;
  staffId: number;
  staffName: string | null;
  preScreeningExplained: boolean;
  procedureExplained: boolean;
  postScreeningExplained: boolean;
  patientAcknowledged: boolean;
  patientAcknowledgementNote: string | null;
  languageExplained: string | null;
  notes: string | null;
  createdAt: string | null;
  updatedAt: string | null;
};

export type OutcomeGuidance = {
  key: string;
  headline: string;
  meaning: string;
  whyDoctorVerification: string;
  nextSteps: string[];
  urgency: "routine" | "soon" | "urgent";
  doctorGuidanceRecorded: boolean;
  reviewStatus: string;
  notADiagnosis: string;
  warningSignsTitle: string;
  warningSigns: string[];
};

export type ReviewWorkspace = {
  screening: ScreeningRow;
  patient: PatientRow | null;
  prediction: PredictionRow | null;
  review: DoctorReviewRow | null;
  reviews: DoctorReviewRow[];
  treatmentGuidance: TreatmentGuidanceRow | null;
  guidanceRecord: GuidanceRecordRow | null;
  history: Array<{
    id: number;
    screeningId: string;
    screeningDate: string | null;
    reviewStatus: string;
    predictedClass: number | null;
    classLabel: string | null;
    confidence: number | null;
    imageUrl: string | null;
    gradcamPath: string | null;
  }>;
  aiGrade: number | null;
  aiGradeLabel: string | null;
  canReview: boolean;
  canSaveGuidance: boolean;
  classNames: string[];
  enhancedImageError?: string | null;
};

export type PredictionRow = {
  id: number;
  predictedClass: number;
  classLabel: string;
  confidence: number;
  probabilities: number[];
  imageQualityStatus: string;
  qualityScore: number | null;
  modelVersion: string;
  modelArch: string;
  device: string | null;
  inferenceTimeMs: number | null;
  gradcamExplanation?: string | null;
  createdAt: string;
};

export type ReportRow = {
  id: number;
  reportId: string;
  screeningId: number;
  screeningCode: string | null;
  patientId: number;
  patientName: string | null;
  patientCode: string | null;
  fileName: string;
  fileSize: number | null;
  version: number;
  generatedAt: string;
  downloadUrl: string;
  previewUrl: string;
};

export type UserRow = {
  id: number;
  name: string;
  email: string | null;
  role: "admin" | "doctor" | "staff";
  is_active: boolean;
  createdAt: string;
  lastLoginAt: string | null;
};

// ---------------- Advanced screening history ----------------

export type HistoryAiBlock = {
  predictedClass: number;
  classLabel: string;
  confidence: number;
  probabilities: number[];
  imageQualityStatus: string;
  qualityScore: number | null;
  modelVersion: string;
};

export type HistoryVerificationBlock = {
  reviewStatus: string;
  verified: boolean;
  verifiedGrade: number | null;
  verifiedGradeLabel: string | null;
  aiGradeConfirmed: boolean | null;
  doctorId: number | null;
  doctorName: string | null;
  reviewedAt: string | null;
  observations: string | null;
  reviewNotes: string | null;
  clinicalAssessment: string | null;
  recaptureReason: string | null;
  guidanceApproved: boolean;
  guidanceApprovedBy: string | null;
  guidanceApprovedAt: string | null;
  followUpDate: string | null;
};

export type HistoryReportBlock = {
  id: number;
  reportId: string;
  fileName: string;
  fileSize: number | null;
  generatedAt: string | null;
  version: number;
  previewUrl: string;
  downloadUrl: string;
};

export type HistoryEntry = {
  id: number;
  screeningId: string;
  screeningDate: string;
  status: string;
  ai: HistoryAiBlock | null;
  verification: HistoryVerificationBlock;
  image: {
    url: string | null;
    gradcamUrl: string | null;
    enhancedUrl: string | null;
    filename: string | null;
    width: number | null;
    height: number | null;
  };
  reports: HistoryReportBlock[];
};

export type PatientHistory = {
  patient: {
    id: number;
    patientId: string;
    name: string;
    age: number | null;
    gender: string | null;
    doctorId: number | null;
    doctorName: string | null;
    createdAt: string | null;
  };
  summary: {
    totalScreenings: number;
    verifiedCount: number;
    pendingCount: number;
    flaggedCount: number;
    reportCount: number;
    firstScreeningDate: string | null;
    lastScreeningDate: string | null;
    aiStageTrend: "improved" | "worsened" | "stable" | null;
    doctorStageTrend: "improved" | "worsened" | "stable" | null;
    latestAiGrade: string | null;
    latestVerifiedGrade: string | null;
  };
  timeline: HistoryEntry[];
  screenings: HistoryEntry[];
  classNames: string[];
};

// ---------------- Notifications ----------------

export type NotificationRow = {
  id: number;
  type: string;
  title: string;
  description: string | null;
  screeningId: number | null;
  screeningCode: string | null;
  patientId: number | null;
  patientCode: string | null;
  link: string | null;
  actorName: string | null;
  isRead: boolean;
  createdAt: string | null;
};

export type NotificationList = {
  items: NotificationRow[];
  total: number;
  unreadCount: number;
};

const unwrap = (r: { data: any }) => r.data?.data;

export function useDashboard() {
  return useQuery({
    queryKey: ["dashboard"],
    queryFn: () => adminApi.dashboard().then(unwrap),
    staleTime: 15_000,
  });
}

export function usePatients(params: Record<string, unknown> = {}) {
  return useQuery({
    queryKey: ["patients", params],
    queryFn: () => patientsApi.list(params).then(unwrap),
    staleTime: 15_000,
  });
}

export function usePatient(id: number | null | undefined) {
  return useQuery({
    queryKey: ["patient", id],
    queryFn: () => patientsApi.get(id as number).then(unwrap),
    enabled: !!id,
  });
}

export function usePatientScreenings(id: number | null | undefined) {
  return useQuery({
    queryKey: ["patientScreenings", id],
    queryFn: () => patientsApi.history(id as number).then(unwrap),
    enabled: !!id,
  });
}

export function useDoctors() {
  return useQuery({
    queryKey: ["doctors"],
    queryFn: () => patientsApi.doctors().then(unwrap),
    staleTime: 120_000,
  });
}

export function useScreenings(params: Record<string, unknown> = {}) {
  return useQuery({
    queryKey: ["screenings", params],
    queryFn: () => screeningsApi.list(params).then(unwrap),
    staleTime: 10_000,
  });
}

export function useScreening(id: number | null | undefined) {
  return useQuery({
    queryKey: ["screening", id],
    queryFn: () => screeningsApi.get(id as number).then(unwrap),
    enabled: !!id,
  });
}

export function usePrediction(id: number | null | undefined) {
  return useQuery({
    queryKey: ["prediction", id],
    queryFn: () => screeningsApi.prediction(id as number).then(unwrap),
    enabled: !!id,
    retry: false,
  });
}

export function useReports(params: Record<string, unknown> = {}) {
  return useQuery({
    queryKey: ["reports", params],
    queryFn: () => reportsApi.list(params).then(unwrap),
    staleTime: 10_000,
  });
}

export function useAdminUsers() {
  return useQuery({
    queryKey: ["adminUsers"],
    queryFn: () => adminApi.users().then(unwrap),
  });
}

export function useActivity() {
  return useQuery({
    queryKey: ["activity"],
    queryFn: () => adminApi.activity().then(unwrap),
  });
}

export function useModelInfo() {
  return useQuery({
    queryKey: ["modelInfo"],
    queryFn: () => adminApi.modelInfo().then(unwrap),
    staleTime: 30_000,
  });
}

export function useModelEvaluation() {
  return useQuery({
    queryKey: ["modelEvaluation"],
    queryFn: () => adminApi.modelEvaluation().then(unwrap),
    staleTime: 5 * 60_000,
  });
}

export function useAdminSettings() {
  return useQuery({
    queryKey: ["adminSettings"],
    queryFn: () => adminApi.settings().then(unwrap),
    staleTime: 30_000,
  });
}

export function useAdminHealth() {
  return useQuery({
    queryKey: ["adminHealth"],
    queryFn: () => adminApi.health().then(unwrap),
    staleTime: 15_000,
  });
}

// ---------------- Stage 4: doctor review ----------------

export function useReviewQueue(params: Record<string, unknown> = {}) {
  return useQuery({
    queryKey: ["reviewQueue", params],
    queryFn: () => reviewApi.queue(params).then(unwrap),
    staleTime: 10_000,
  });
}

export function useReviewWorkspace(id: number | null | undefined) {
  return useQuery({
    queryKey: ["reviewWorkspace", id],
    queryFn: () => reviewApi.get(id as number).then(unwrap),
    enabled: !!id,
    retry: false,
  });
}

export function useTreatmentGuidance(id: number | null | undefined) {
  return useQuery({
    queryKey: ["treatmentGuidance", id],
    queryFn: () => reviewApi.guidance(id as number).then(unwrap),
    enabled: !!id,
  });
}

// ---------------- Stage 4: patient guidance ----------------

export function useGuidanceContent() {
  return useQuery({
    queryKey: ["guidanceContent"],
    queryFn: () => guidanceApi.content().then(unwrap),
    staleTime: 5 * 60_000,
  });
}

export function useScreeningGuidance(id: number | null | undefined) {
  return useQuery({
    queryKey: ["screeningGuidance", id],
    queryFn: () => guidanceApi.forScreening(id as number).then(unwrap),
    enabled: !!id,
  });
}

export function useGuidanceRecord(id: number | null | undefined) {
  return useQuery({
    queryKey: ["guidanceRecord", id],
    queryFn: () => guidanceApi.record(id as number).then(unwrap),
    enabled: !!id,
  });
}

// ---------------- Advanced screening history ----------------

export function usePatientHistory(id: number | null | undefined) {
  return useQuery({
    queryKey: ["patientHistory", id],
    queryFn: () => patientsApi.screeningHistory(id as number).then(unwrap),
    enabled: !!id,
    retry: false,
  });
}

// ---------------- Notifications ----------------

export function useNotifications() {
  return useQuery({
    queryKey: ["notifications"],
    queryFn: () => notificationsApi.list({ limit: 30 }).then(unwrap),
    staleTime: 10_000,
    refetchInterval: 30_000,
    refetchOnWindowFocus: true,
  });
}

// ---------------- Mutations ----------------

export function useCreatePatient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: any) => patientsApi.create(data),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["patients"] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useUpdatePatient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: any }) => patientsApi.update(id, data),
    onSuccess: (_r, vars) => {
      void qc.invalidateQueries({ queryKey: ["patients"] });
      void qc.invalidateQueries({ queryKey: ["patient", vars.id] });
    },
  });
}

export function useDeletePatient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => patientsApi.remove(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["patients"] }),
  });
}

export function useUploadImage() {
  return useMutation({
    mutationFn: (form: FormData) => screeningsApi.upload(form),
  });
}

export function useStartScreening() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: { patientId: number; imagePath: string; width?: number; height?: number }) =>
      screeningsApi.start(data),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["screenings"] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
      void qc.invalidateQueries({ queryKey: ["patientScreenings"] });
    },
  });
}

export function useSaveReview() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: any }) => screeningsApi.review(id, data),
    onSuccess: (_r, vars) => {
      void qc.invalidateQueries({ queryKey: ["screening", vars.id] });
      void qc.invalidateQueries({ queryKey: ["screenings"] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useRecordReferral() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => screeningsApi.referral(id),
    onSuccess: (_r, id) => {
      void qc.invalidateQueries({ queryKey: ["screening", id] });
      void qc.invalidateQueries({ queryKey: ["screenings"] });
    },
  });
}

export function useGenerateReport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (screeningId: number) => reportsApi.generate(screeningId),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["reports"] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useEmailReport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, recipient }: { id: number; recipient: string }) => reportsApi.email(id, recipient),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["emailLogs"] }),
  });
}

export function useCreateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: any) => adminApi.createUser(data),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["adminUsers"] }),
  });
}

export function useUpdateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: any }) => adminApi.updateUser(id, data),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["adminUsers"] }),
  });
}

export function useDeactivateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => adminApi.deactivateUser(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["adminUsers"] }),
  });
}

// ---------------- Stage 4 mutations ----------------

/** Invalidates every view that shows a screening's review state. */
function invalidateReviewState(qc: ReturnType<typeof useQueryClient>, id: number) {
  void qc.invalidateQueries({ queryKey: ["reviewWorkspace", id] });
  void qc.invalidateQueries({ queryKey: ["treatmentGuidance", id] });
  void qc.invalidateQueries({ queryKey: ["screening", id] });
  void qc.invalidateQueries({ queryKey: ["screeningGuidance", id] });
  void qc.invalidateQueries({ queryKey: ["screenings"] });
  void qc.invalidateQueries({ queryKey: ["reviewQueue"] });
  void qc.invalidateQueries({ queryKey: ["patientScreenings"] });
  void qc.invalidateQueries({ queryKey: ["dashboard"] });
}

export function useStartReview() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => reviewApi.start(id),
    onSuccess: (_r, id) => invalidateReviewState(qc, id),
  });
}

export function useSubmitReview() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: any }) => reviewApi.submit(id, data),
    onSuccess: (_r, vars) => invalidateReviewState(qc, vars.id),
  });
}

export function useSaveTreatmentGuidance() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: any }) => reviewApi.saveGuidance(id, data),
    onSuccess: (_r, vars) => invalidateReviewState(qc, vars.id),
  });
}

export function useSaveGuidanceRecord() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: any }) => guidanceApi.saveRecord(id, data),
    onSuccess: (_r, vars) => {
      void qc.invalidateQueries({ queryKey: ["guidanceRecord", vars.id] });
      void qc.invalidateQueries({ queryKey: ["screeningGuidance", vars.id] });
      void qc.invalidateQueries({ queryKey: ["reviewWorkspace", vars.id] });
      void qc.invalidateQueries({ queryKey: ["screening", vars.id] });
    },
  });
}

// ---------------- Notification mutations ----------------

export function useMarkNotificationRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => notificationsApi.markRead(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["notifications"] }),
  });
}

export function useMarkAllNotificationsRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => notificationsApi.markAllRead(),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["notifications"] }),
  });
}
