import type { ComponentProps } from 'react'

interface TextAreaFieldProps extends ComponentProps<'textarea'> {
  name: string
  label: string
  error?: string
}

export function TextAreaField({ name, label, error, ...props }: TextAreaFieldProps) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={name} className="text-sm font-medium">
        {label}
      </label>
      <textarea
        id={name}
        name={name}
        rows={2}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${name}-note` : undefined}
        className="w-full rounded-lg border border-input px-3 py-2 text-base outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 aria-invalid:border-destructive md:text-sm"
        {...props}
      />
      {error && (
        <p id={`${name}-note`} className="text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}
