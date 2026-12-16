import React, { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "@/auth/AuthProvider";
import { ToastProvider } from "@/components/ui/Toast";
import { AppShell } from "@/components/layout/AppShell";
import { ProtectedRoute } from "@/components/layout/ProtectedRoute";
import { Spinner } from "@/components/ui/Spinner";
import { BackendConnectionAlert } from "@/components/ui/BackendConnectionAlert";
import { ConnectionStatusBanner } from "@/components/ui/ConnectionStatusBanner";

const LandingPage = lazy(() => import("@/pages/LandingPage"));
const LoginPage = lazy(() => import("@/pages/LoginPage"));
const DashboardPage = lazy(() => import("@/pages/DashboardPage"));
const PatientsPage = lazy(() => import("@/pages/PatientsPage"));
const PatientDetailPage = lazy(() => import("@/pages/PatientDetailPage"));
const PatientHistoryPage = lazy(() => import("@/pages/PatientHistoryPage"));
const ScreeningsPage = lazy(() => import("@/pages/ScreeningsPage"));
const ScreeningPage = lazy(() => import("@/pages/ScreeningPage"));
const ResultsPage = lazy(() => import("@/pages/ResultsPage"));
const DoctorReviewPage = lazy(() => import("@/pages/DoctorReviewPage"));
const PatientGuidancePage = lazy(() => import("@/pages/PatientGuidancePage"));
const ExplainPage = lazy(() => import("@/pages/ExplainPage"));
const ReportsPage = lazy(() => import("@/pages/ReportsPage"));
const AdminPage = lazy(() => import("@/pages/AdminPage"));
const ModelEvaluationPage = lazy(() => import("@/pages/ModelEvaluationPage"));
const StaffPage = lazy(() => import("@/pages/StaffPage"));
const HelpPage = lazy(() => import("@/pages/HelpPage"));
const SignupPage = lazy(() => import("@/pages/SignupPage"));
const VoiceAssistantPage = lazy(() => import("@/pages/VoiceAssistantPage"));
const LanguageTestPage = lazy(() => import("@/pages/LanguageTestPage"));
const NotFoundPage = lazy(() => import("@/pages/NotFoundPage"));

const PageFallback: React.FC = () => (
  <div className="flex min-h-[60vh] items-center justify-center">
    <Spinner size={32} />
  </div>
);

const Shell: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <AppShell>
    <Suspense fallback={<PageFallback />}>{children}</Suspense>
  </AppShell>
);

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <BackendConnectionAlert />
          <ConnectionStatusBanner />
          <Suspense fallback={<PageFallback />}>
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/signup" element={<SignupPage />} />
              <Route path="/voice" element={<VoiceAssistantPage />} />
              <Route path="/language-test" element={<LanguageTestPage />} />

              <Route
                path="/dashboard"
                element={
                  <ProtectedRoute>
                    <Shell>
                      <DashboardPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/patients"
                element={
                  <ProtectedRoute>
                    <Shell>
                      <PatientsPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/patients/:id"
                element={
                  <ProtectedRoute>
                    <Shell>
                      <PatientDetailPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/patients/:id/history"
                element={
                  <ProtectedRoute>
                    <Shell>
                      <PatientHistoryPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/screenings"
                element={
                  <ProtectedRoute>
                    <Shell>
                      <ScreeningsPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/screenings/new"
                element={
                  <ProtectedRoute>
                    <Shell>
                      <ScreeningPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/screenings/:id"
                element={
                  <ProtectedRoute>
                    <Shell>
                      <ResultsPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/screenings/:id/explain"
                element={
                  <ProtectedRoute>
                    <Shell>
                      <ExplainPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/doctor-review"
                element={
                  <ProtectedRoute roles={["doctor", "admin"]}>
                    <Shell>
                      <DoctorReviewPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/doctor-review/:id"
                element={
                  <ProtectedRoute roles={["doctor", "admin"]}>
                    <Shell>
                      <DoctorReviewPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/patient-guidance"
                element={
                  <ProtectedRoute roles={["staff", "doctor", "admin"]}>
                    <Shell>
                      <PatientGuidancePage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/patient-guidance/:id"
                element={
                  <ProtectedRoute roles={["staff", "doctor", "admin"]}>
                    <Shell>
                      <PatientGuidancePage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/reports"
                element={
                  <ProtectedRoute>
                    <Shell>
                      <ReportsPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin"
                element={
                  <ProtectedRoute roles={["admin"]}>
                    <Shell>
                      <AdminPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/model-evaluation"
                element={
                  <ProtectedRoute roles={["admin"]}>
                    <Shell>
                      <ModelEvaluationPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/staff"
                element={
                  <ProtectedRoute roles={["staff"]}>
                    <Shell>
                      <StaffPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/help"
                element={
                  <ProtectedRoute>
                    <Shell>
                      <HelpPage />
                    </Shell>
                  </ProtectedRoute>
                }
              />
              <Route path="/app" element={<Navigate to="/dashboard" replace />} />
              <Route path="*" element={<NotFoundPage />} />
            </Routes>
          </Suspense>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
