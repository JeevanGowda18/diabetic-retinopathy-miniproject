import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  adminApi,
  patientsApi,
  reportsApi,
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
  hasGradcam: boolean;
  prediction?: { predictedClass: number; classLabel: string; confidence: number } | null;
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
