import { FormError } from '@/components/FormError'
import { QueryState } from '@/components/QueryState'
import { Button } from '@/components/ui/button'
import { useDecideReport, useReports } from '@/hooks/useAdmin'
import type { Report } from '@/services/admin'
import { toApiError } from '@/services/api'
import { formatTime } from '@/utils/time'

function ReportCard({ report }: { report: Report }) {
  const decide = useDecideReport()
  const about = report.food_name ? ` about ${report.food_name}` : ''
  return (
    <li className="space-y-3 rounded-2xl border bg-card p-5">
      <div>
        <h2 className="text-lg font-semibold wrap-anywhere">{report.reported_user.name}</h2>
        <p className="text-sm text-muted-foreground wrap-anywhere">
          {report.reported_user.email} · {report.reported_user.role.toLowerCase()}
        </p>
      </div>
      <p className="whitespace-pre-line wrap-anywhere">{report.reason}</p>
      <p className="text-sm text-muted-foreground wrap-anywhere">
        Reported by {report.reporter.name} ({report.reporter.role.toLowerCase()}){about},{' '}
        {formatTime(report.created_at)}
      </p>
      {decide.error && <FormError message={toApiError(decide.error).message} />}
      <div className="flex gap-2">
        <Button
          size="lg"
          disabled={decide.isPending}
          onClick={() => decide.mutate({ id: report.id, status: 'RESOLVED' })}
        >
          Mark resolved
        </Button>
        <Button
          size="lg"
          variant="ghost"
          disabled={decide.isPending}
          onClick={() => decide.mutate({ id: report.id, status: 'DISMISSED' })}
        >
          Dismiss
        </Button>
      </div>
    </li>
  )
}

export function ReportsPage() {
  const query = useReports()
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold text-primary">Reports</h1>
        <p className="mt-1 text-muted-foreground">
          A report is one person's word. Check it before you suspend anyone under Users.
        </p>
      </div>
      <QueryState query={query} loading="Loading reports…" />
      {query.data?.length === 0 && (
        <p className="rounded-2xl border border-dashed p-10 text-center text-muted-foreground">
          There are no open reports.
        </p>
      )}
      <ul className="grid gap-4">
        {query.data?.map((report) => (
          <ReportCard key={report.id} report={report} />
        ))}
      </ul>
    </div>
  )
}
