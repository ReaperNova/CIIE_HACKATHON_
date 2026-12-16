import { ArrowRight } from 'lucide-react'
import { Link, Navigate } from 'react-router'
import { buttonVariants } from '@/components/ui/button'
import { useAuth } from '@/hooks/useAuth'
import { homePath, roleOptions } from '@/utils/roles'

export function LandingPage() {
  const { user } = useAuth()
  if (user) return <Navigate to={homePath[user.role]} replace />

  return (
    <>
      <div className="mb-8 max-w-2xl sm:mb-12">
        <h1 className="text-4xl font-semibold tracking-tight text-primary sm:text-5xl">
          SecondServe
        </h1>
        <p className="mt-3 text-xl text-muted-foreground">Give surplus food a second chance.</p>
      </div>
      <ul className="grid gap-4 md:grid-cols-3">
        {roleOptions.map(({ slug, title, description, cta, icon: Icon }) => (
          <li key={slug} className="flex flex-col rounded-2xl border bg-card p-6">
            <span className="mb-5 flex size-12 items-center justify-center rounded-xl bg-highlight text-highlight-foreground">
              <Icon aria-hidden className="size-6" />
            </span>
            <h2 className="text-lg font-semibold">{title}</h2>
            <p className="mt-2 mb-6 flex-1 text-muted-foreground">{description}</p>
            <Link to={`/register/${slug}`} className={buttonVariants({ size: 'lg' })}>
              {cta}
              <ArrowRight aria-hidden />
            </Link>
          </li>
        ))}
      </ul>
      <p className="mt-8 text-center text-muted-foreground">
        Already have an account?{' '}
        <Link to="/login" className="font-medium text-primary underline underline-offset-4">
          Log in
        </Link>
      </p>
    </>
  )
}
