import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AuthProvider, useAuth } from '@/contexts/AuthContext'
import { ToastProvider } from '@/components/ui/Toast'
import { AppLayout } from '@/layouts/AppLayout'
import { LoginPage } from '@/pages/LoginPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { BedsPage } from '@/pages/BedsPage'
import { PatientsPage } from '@/pages/PatientsPage'
import { PredictionsPage } from '@/pages/PredictionsPage'
import { DischargesPage } from '@/pages/DischargesPage'
import { HousekeepingPage } from '@/pages/HousekeepingPage'
import { AdmissionsPage } from '@/pages/AdmissionsPage'
import { AnalyticsPage } from '@/pages/AnalyticsPage'
import { AdminPage } from '@/pages/AdminPage'
import { Skeleton } from '@/components/ui/Primitives'
import { KineticIntro } from '@/components/ui/KineticIntro'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15000,
      retry: 1,
    },
  },
})

function ProtectedRoute({
  children,
  permission,
}: {
  children: React.ReactNode
  permission?: string
}) {
  const { user, isLoading, hasPermission } = useAuth()

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F2F2F7] p-8">
        <Skeleton className="h-40 w-full max-w-md rounded-3xl" />
      </div>
    )
  }

  if (!user) {
    return <Navigate to="/login" replace />
  }

  if (permission && !hasPermission(permission)) {
    return (
      <AppLayout>
        <div className="rounded-3xl border border-[#FF9500]/30 bg-[#FF9500]/10 p-6 text-sm text-[#8F4D00]">
          Your role ({user.role_display_name}) does not have permission to access this module.
        </div>
      </AppLayout>
    )
  }

  return <AppLayout>{children}</AppLayout>
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ToastProvider>
          <KineticIntro />
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route
                path="/"
                element={
                  <ProtectedRoute permission="dashboard:view">
                    <DashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/beds"
                element={
                  <ProtectedRoute permission="beds:view">
                    <BedsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/patients"
                element={
                  <ProtectedRoute permission="patients:view">
                    <PatientsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/predictions"
                element={
                  <ProtectedRoute permission="predictions:view">
                    <PredictionsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/discharges"
                element={
                  <ProtectedRoute permission="patients:view">
                    <DischargesPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/housekeeping"
                element={
                  <ProtectedRoute permission="housekeeping:view">
                    <HousekeepingPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admissions"
                element={
                  <ProtectedRoute permission="admissions:view">
                    <AdmissionsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/analytics"
                element={
                  <ProtectedRoute permission="analytics:view">
                    <AnalyticsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin"
                element={
                  <ProtectedRoute permission="users:manage">
                    <AdminPage />
                  </ProtectedRoute>
                }
              />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  )
}

export default App
