import { Camera } from 'lucide-react'
import { useEffect, useState } from 'react'

export function PhotoField({ error }: { error?: string }) {
  const [preview, setPreview] = useState<string | null>(null)

  useEffect(() => {
    return () => {
      if (preview) URL.revokeObjectURL(preview)
    }
  }, [preview])

  return (
    <div className="space-y-1.5">
      <label htmlFor="photo" className="block text-sm font-medium">
        Food photo
        <span className="relative mt-1.5 flex h-52 cursor-pointer flex-col items-center justify-center gap-2 overflow-hidden rounded-lg border border-dashed border-input bg-muted text-muted-foreground focus-within:ring-3 focus-within:ring-ring/50">
          {preview ? (
            <img src={preview} alt="Your selected food" className="size-full object-cover" />
          ) : (
            <>
              <Camera aria-hidden className="size-8" />
              Take or choose a photo
            </>
          )}
          <input
            id="photo"
            name="photo"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            required
            aria-describedby="photo-note"
            className="absolute inset-0 cursor-pointer opacity-0"
            onChange={(event) => {
              const file = event.target.files?.[0]
              setPreview(file ? URL.createObjectURL(file) : null)
            }}
          />
        </span>
      </label>
      <p
        id="photo-note"
        className={`text-sm ${error ? 'text-destructive' : 'text-muted-foreground'}`}
      >
        {error ?? 'JPG, PNG or WebP.'}
      </p>
    </div>
  )
}
