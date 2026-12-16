import { FormError } from '@/components/FormError'
import { Button } from '@/components/ui/button'
import { toApiError } from '@/services/api'

interface QueryStateProps {
  query: { isLoading: boolean; error: unknown; data: unknown; refetch: () => unknown }
  loading: string
}

/** Loading and first-load error messages. Renders nothing once there is data to show. */
export function QueryState({ query, loading }: QueryStateProps) {
  if (query.isLoading) return <p className="text-muted-foreground">{loading}</p>
  if (!query.error || query.data) return null
  return (
    <div className="max-w-md space-y-4">
      <FormError message={toApiError(query.error).message} />
      <Button size="lg" onClick={() => query.refetch()}>
        Try again
      </Button>
    </div>
  )
}
