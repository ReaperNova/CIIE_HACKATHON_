import { Navigate, Route, Routes } from 'react-router'
import { RequireRole } from '@/components/RequireRole'
import { AppLayout } from '@/layouts/AppLayout'
import { HomePage } from '@/pages/HomePage'
import { LandingPage } from '@/pages/LandingPage'
import { LoginPage } from '@/pages/LoginPage'
import { RegisterPage } from '@/pages/RegisterPage'
import { StatusPage } from '@/pages/StatusPage'
import type { Role } from '@/services/auth'
import { homePath } from '@/utils/roles'

const roles = Object.keys(homePath) as Role[]

export function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<LandingPage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="register/:role" element={<RegisterPage />} />
        <Route path="status" element={<StatusPage />} />
        {roles.map((role) => (
          <Route key={role} path={homePath[role]} element={<RequireRole role={role} />}>
            <Route index element={<HomePage />} />
          </Route>
        ))}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
