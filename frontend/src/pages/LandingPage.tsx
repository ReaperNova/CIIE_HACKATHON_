import { cn } from 'cn'
import { Link, Navigate } from 'react-router'
import { ServingArt } from '@/components/ServingArt'
import { buttonVariants } from '@/components/ui/button'
import { useAuth } from '@/hooks/useAuth'
import { homePath, roleOptions } from '@/utils/roles'

/* Each role is one compartment of the tray. Donors get the large one on wider screens. */
const compartment = {
  DONOR: {
    box: 'bg-highlight text-highlight-foreground lg:row-span-2 lg:p-8',
    art: '-right-24 top-1/2 size-48 -translate-y-1/2 sm:-right-6 sm:size-56 lg:top-auto lg:-right-12 lg:-bottom-24 lg:size-88 lg:translate-y-0',
    text: 'lg:max-w-80',
    title: 'lg:text-5xl',
    description: 'lg:text-lg',
  },
  NGO: {
    box: 'bg-secondary text-secondary-foreground',
    art: '-right-16 top-1/2 w-38 -translate-y-1/2 sm:right-5 sm:w-44',
    text: '',
    title: '',
    description: '',
  },
  STUDENT: {
    box: 'bg-background text-foreground',
    art: '-right-16 top-1/2 size-36 -translate-y-1/2 sm:right-5 sm:size-44',
    text: '',
    title: '',
    description: '',
  },
}

export function LandingPage() {
  const { user } = useAuth()
  if (user) return <Navigate to={homePath[user.role]} replace />

  return (
    <>
      <h1 className="mb-6 max-w-[14ch] font-display text-5xl leading-[0.95] font-bold tracking-tight text-balance text-primary [font-stretch:85%] sm:mb-9 sm:text-7xl lg:max-w-none lg:text-[5.25rem]">
        Give surplus food a&nbsp;second chance.
      </h1>
      <div className="rounded-[2rem] bg-primary p-2.5 sm:rounded-[2.5rem] sm:p-4">
        <ul className="grid gap-2.5 sm:gap-4 lg:grid-cols-2 lg:grid-rows-[repeat(2,minmax(15rem,auto))]">
          {roleOptions.map(({ role, slug, title, description, cta, icon: Icon }) => {
            const style = compartment[role]
            return (
              <li
                key={slug}
                className={cn(
                  'relative flex overflow-hidden rounded-[1.375rem] p-5 sm:rounded-3xl sm:p-6',
                  style.box,
                )}
              >
                <ServingArt role={role} className={cn('absolute max-[350px]:hidden', style.art)} />
                <div
                  className={cn(
                    'relative flex max-w-[12.25rem] flex-col items-start sm:max-w-60',
                    style.text,
                  )}
                >
                  <h2
                    className={cn(
                      'font-display text-2xl leading-none font-bold [font-stretch:90%] sm:text-3xl',
                      style.title,
                    )}
                  >
                    {title}
                  </h2>
                  <p className={cn('mt-2 mb-4 sm:mb-5', style.description)}>{description}</p>
                  <Link
                    to={`/register/${slug}`}
                    className={buttonVariants({ size: 'lg' })}
                  >
                    <Icon aria-hidden />
                    {cta}
                  </Link>
                </div>
              </li>
            )
          })}
        </ul>
        <p className="px-3 pt-4 pb-2 text-primary-foreground sm:pt-5 sm:pb-1">
          Already have an account?{' '}
          <Link
            to="/login"
            className="rounded-sm font-medium underline underline-offset-4 outline-none focus-visible:ring-3 focus-visible:ring-highlight"
          >
            Log in
          </Link>
        </p>
      </div>
    </>
  )
}
