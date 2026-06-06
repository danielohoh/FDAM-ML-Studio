import { lazy, Suspense } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { DashboardLayout } from '@/widgets/layout/DashboardLayout'
import { PageSpinner, ErrorState } from '@/shared/ui/States'

const DashboardPage  = lazy(() => import('@/pages/dashboard/DashboardPage'))
const DatasetsPage   = lazy(() => import('@/pages/datasets/DatasetsPage'))
const TrainingPage   = lazy(() => import('@/pages/training/TrainingPage'))
const ModelsPage     = lazy(() => import('@/pages/models/ModelsPage'))
const PredictionsPage = lazy(() => import('@/pages/predictions/PredictionsPage'))
const SettingsPage   = lazy(() => import('@/pages/settings/SettingsPage'))
// Phase 6-E: Workspace + Company/Brand management
const WorkspacePage  = lazy(() => import('@/pages/workspace/WorkspacePage'))
const CompaniesPage  = lazy(() => import('@/pages/companies/CompaniesPage'))
// Phase 6-F: Feature Template management
const FeatureTemplatesPage = lazy(() => import('@/pages/featureTemplates/FeatureTemplatesPage'))

export function AppRouter() {
  return (
    <BrowserRouter>
      <Suspense fallback={<PageSpinner />}>
        <Routes>
          <Route element={<DashboardLayout />}>
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard"   element={<DashboardPage />} />
            <Route path="workspace"         element={<WorkspacePage />} />
            <Route path="companies"         element={<CompaniesPage />} />
            <Route path="feature-templates" element={<FeatureTemplatesPage />} />
            <Route path="datasets"          element={<DatasetsPage />} />
            <Route path="training"    element={<TrainingPage />} />
            <Route path="models"      element={<ModelsPage />} />
            <Route path="predictions" element={<PredictionsPage />} />
            <Route path="settings"    element={<SettingsPage />} />
          </Route>
          <Route
            path="*"
            element={
              <div style={{ padding: 'var(--space-6)' }}>
                <ErrorState message="페이지를 찾을 수 없습니다. (404)" />
              </div>
            }
          />
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}
