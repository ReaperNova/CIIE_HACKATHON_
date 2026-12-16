import { Route, Routes } from 'react-router'
import { PublicLayout } from '@/layouts/PublicLayout'
import { StatusPage } from '@/pages/StatusPage'

export function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route index element={<StatusPage />} />
      </Route>
    </Routes>
  )
}
