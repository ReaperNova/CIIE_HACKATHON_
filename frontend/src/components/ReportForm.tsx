import { Flag } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { FormError } from '@/components/FormError'
import { TextAreaField } from '@/components/TextAreaField'
import { Button } from '@/components/ui/button'
import { useSendReport } from '@/hooks/useClaims'
import { toApiError } from '@/services/api'

/** `path` is the claim or listing to report, such as `/claims/<id>`. */
export function ReportForm({ path, label }: { path: string; label: string }) {
  const [open, setOpen] = useState(false)
  const report = useSendReport()

  if (report.isSuccess) {
    return (
      <p role="status" className="text-sm text-muted-foreground">
        Thank you. An admin will look at your report.
      </p>
    )
  }
  if (!open) {
    return (
      <Button variant="ghost" size="lg" onClick={() => setOpen(true)}>
        <Flag aria-hidden />
        {label}
      </Button>
    )
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const reason = String(new FormData(event.currentTarget).get('reason'))
    report.mutate({ path, reason })
  }

  return (
    <form onSubmit={handleSubmit} className="w-full space-y-3">
      <TextAreaField name="reason" label="What went wrong?" required maxLength={1000} />
      {report.error && <FormError message={toApiError(report.error).message} />}
      <div className="flex gap-2">
        <Button type="submit" size="lg" disabled={report.isPending}>
          Send report
        </Button>
        <Button type="button" size="lg" variant="ghost" onClick={() => setOpen(false)}>
          Back
        </Button>
      </div>
    </form>
  )
}
