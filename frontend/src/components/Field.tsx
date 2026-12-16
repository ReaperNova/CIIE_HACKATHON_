import { useId, type ComponentProps } from 'react'
import { Input } from '@/components/ui/input'

interface FieldProps extends ComponentProps<'input'> {
  name: string
  label: string
  hint?: string
  error?: string
}

export function Field({ name, label, hint, error, ...props }: FieldProps) {
  const note = error ?? hint
  // Several cards on one page can show the same field.
  const id = useId()
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      <Input
        id={id}
        name={name}
        required
        aria-invalid={error ? true : undefined}
        aria-describedby={note ? `${id}-note` : undefined}
        {...props}
      />
      {note && (
        <p
          id={`${id}-note`}
          className={`text-sm ${error ? 'text-destructive' : 'text-muted-foreground'}`}
        >
          {note}
        </p>
      )}
    </div>
  )
}
