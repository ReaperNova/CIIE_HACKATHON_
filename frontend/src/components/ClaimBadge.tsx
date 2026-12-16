import type { ClaimStatus } from '@/services/claims'

const quiet = 'bg-muted text-muted-foreground'
const badges: Record<ClaimStatus, [label: string, style: string]> = {
  REQUESTED: ['Waiting for answer', 'bg-accent text-accent-foreground'],
  RESERVED: ['Reserved', 'bg-primary text-primary-foreground'],
  COLLECTED: ['Collected', quiet],
  REJECTED: ['Not accepted', quiet],
  CANCELLED: ['Cancelled', quiet],
  EXPIRED: ['Not collected', 'bg-destructive/10 text-destructive'],
}

export function ClaimBadge({ status }: { status: ClaimStatus }) {
  const [label, style] = badges[status]
  return (
    <span className={`shrink-0 rounded-full px-3 py-1 text-xs font-medium ${style}`}>{label}</span>
  )
}
