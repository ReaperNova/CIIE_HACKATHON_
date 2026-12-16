import { NavLink, Outlet } from 'react-router'

const tabs = [
  ['/admin', 'Donations'],
  ['/admin/ngos', 'NGOs'],
  ['/admin/reports', 'Reports'],
  ['/admin/users', 'Users'],
]

export function AdminLayout() {
  return (
    <div className="space-y-8">
      <nav aria-label="Admin" className="flex flex-wrap gap-2">
        {tabs.map(([to, label]) => (
          <NavLink
            key={to}
            to={to}
            end
            className={({ isActive }) =>
              `rounded-full px-4 py-2 font-medium ${isActive ? 'bg-primary text-primary-foreground' : 'bg-secondary hover:bg-accent'}`
            }
          >
            {label}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </div>
  )
}
