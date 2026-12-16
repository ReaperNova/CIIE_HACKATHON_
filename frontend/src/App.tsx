import { Navigate, Route, Routes } from 'react-router'
import { RequireRole } from '@/components/RequireRole'
import { AppLayout } from '@/layouts/AppLayout'
import { NGOQueuePage } from '@/pages/admin/NGOQueuePage'
import { CreateDonationPage } from '@/pages/donor/CreateDonationPage'
import { DonorDashboard } from '@/pages/donor/DonorDashboard'
import { LandingPage } from '@/pages/LandingPage'
import { LoginPage } from '@/pages/LoginPage'
import { NotificationsPage } from '@/pages/NotificationsPage'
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
            <Route path="location" element={<LocationPage home={homePath[role]} />} />
          </Route>
        ))}
        <Route path={homePath.ADMIN} element={<RequireRole role="ADMIN" />}>
          <Route index element={<NGOQueuePage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
