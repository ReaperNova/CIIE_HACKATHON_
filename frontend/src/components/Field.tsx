import type { ComponentProps } from 'react'
import { Input } from '@/components/ui/input'

interface FieldProps extends ComponentProps<'input'> {
  name: string
  label: string
  hint?: string
  error?: string
}

export function Field({ name, label, hint, error, ...props }: FieldProps) {
  const note = error ?? hint
  return (
    <div className="space-y-1.5">
      <label htmlFor={name} className="text-sm font-medium">
        {label}
      </label>
      <Input
        id={name}
        name={name}
        required
        aria-invalid={error ? true : undefined}
        aria-describedby={note ? `${name}-note` : undefined}
        {...props}
      />
      {note && (
        <p
          id={`${name}-note`}
          className={`text-sm ${error ? 'text-destructive' : 'text-muted-foreground'}`}
        >
          {note}
        </p>
      )}
    </div>
  )
}
