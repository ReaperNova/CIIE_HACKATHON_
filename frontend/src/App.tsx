import { Navigate, Route, Routes } from 'react-router'
import { RequireRole } from '@/components/RequireRole'
import { AdminLayout } from '@/layouts/AdminLayout'
import { AppLayout } from '@/layouts/AppLayout'
import { DonationsPage } from '@/pages/admin/DonationsPage'
import { NGOQueuePage } from '@/pages/admin/NGOQueuePage'
import { ReportsPage } from '@/pages/admin/ReportsPage'
import { UsersPage } from '@/pages/admin/UsersPage'
import { CreateDonationPage } from '@/pages/donor/CreateDonationPage'
import { DonorDashboard } from '@/pages/donor/DonorDashboard'
import { LandingPage } from '@/pages/LandingPage'
import { LoginPage } from '@/pages/LoginPage'
import { NotificationsPage } from '@/pages/NotificationsPage'
import { ClaimsPage } from '@/pages/receiver/ClaimsPage'
import { FoodPage } from '@/pages/receiver/FoodPage'
import { LocationPage } from '@/pages/receiver/LocationPage'
import { NearbyPage } from '@/pages/receiver/NearbyPage'
import { RegisterPage } from '@/pages/RegisterPage'
import { StatusPage } from '@/pages/StatusPage'
import { homePath } from '@/utils/roles'

export function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<LandingPage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="register/:role" element={<RegisterPage />} />
        <Route path="status" element={<StatusPage />} />
        <Route path="notifications" element={<RequireRole />}>
          <Route index element={<NotificationsPage />} />
        </Route>
        <Route path={homePath.DONOR} element={<RequireRole role="DONOR" />}>
          <Route index element={<DonorDashboard />} />
          <Route path="new" element={<CreateDonationPage />} />
        </Route>
        {(['STUDENT', 'NGO'] as const).map((role) => (
          <Route key={role} path={homePath[role]} element={<RequireRole role={role} />}>
            <Route index element={<NearbyPage />} />
            <Route path="food/:id" element={<FoodPage home={homePath[role]} />} />
            <Route path="claims" element={<ClaimsPage home={homePath[role]} />} />
            <Route path="location" element={<LocationPage home={homePath[role]} />} />
          </Route>
        ))}
        <Route path={homePath.ADMIN} element={<RequireRole role="ADMIN" />}>
          <Route element={<AdminLayout />}>
            <Route index element={<DonationsPage />} />
            <Route path="ngos" element={<NGOQueuePage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="users" element={<UsersPage />} />
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
