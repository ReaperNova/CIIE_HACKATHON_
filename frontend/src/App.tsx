import { Navigate, Route, Routes } from 'react-router'
import { RequireRole } from '@/components/RequireRole'
import { AppLayout } from '@/layouts/AppLayout'
import { HomePage } from '@/pages/HomePage'
import { CreateDonationPage } from '@/pages/donor/CreateDonationPage'
import { DonorDashboard } from '@/pages/donor/DonorDashboard'
import { LandingPage } from '@/pages/LandingPage'
import { LoginPage } from '@/pages/LoginPage'
import { RegisterPage } from '@/pages/RegisterPage'
import { StatusPage } from '@/pages/StatusPage'
import type { Role } from '@/services/auth'
import { homePath } from '@/utils/roles'

// Roles whose own dashboard is not built yet.
const placeholderRoles: Role[] = ['STUDENT', 'NGO', 'ADMIN']

export function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<LandingPage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="register/:role" element={<RegisterPage />} />
        <Route path="status" element={<StatusPage />} />
        <Route path="donor" element={<RequireRole role="DONOR" />}>
          <Route index element={<DonorDashboard />} />
          <Route path="new" element={<CreateDonationPage />} />
        </Route>
        {placeholderRoles.map((role) => (
          <Route key={role} path={homePath[role]} element={<RequireRole role={role} />}>
            <Route index element={<HomePage />} />
          </Route>
        ))}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
