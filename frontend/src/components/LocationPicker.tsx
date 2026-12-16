import { LocateFixed } from 'lucide-react'
import { lazy, Suspense, useState } from 'react'
import type { Coordinates } from '@/components/LocationMap'
import { Button } from '@/components/ui/button'

// Leaflet is large, so only pages with a map download it.
const LocationMap = lazy(() => import('@/components/LocationMap'))

interface LocationPickerProps {
  label: string
  value: Coordinates | null
  onChange: (value: Coordinates) => void
  error?: string
}

export function LocationPicker({ label, value, onChange, error }: LocationPickerProps) {
  const [locating, setLocating] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)

  function useCurrentLocation() {
    if (!navigator.geolocation) {
      setProblem('This browser cannot share your location. Tap the map to place the pin.')
      return
    }
    setLocating(true)
    setProblem(null)
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLocating(false)
        onChange({ latitude: coords.latitude, longitude: coords.longitude })
      },
      () => {
        setLocating(false)
        setProblem('We could not get your location. Tap the map to place the pin.')
      },
      { enableHighAccuracy: true, timeout: 10_000 },
    )
  }

  const message = error ?? problem
  return (
    <fieldset className="space-y-2">
      <legend className="mb-1.5 text-sm font-medium">{label}</legend>
      <Button
        type="button"
        variant="secondary"
        size="lg"
        className="w-full"
        disabled={locating}
        onClick={useCurrentLocation}
      >
        <LocateFixed aria-hidden />
        {locating ? 'Finding you…' : 'Use my current location'}
      </Button>
      <p className="text-sm text-muted-foreground">Or tap the map to zoom in, then tap your exact spot.</p>
      <div className="h-64 overflow-hidden rounded-lg border">
        <Suspense fallback={<div className="size-full animate-pulse bg-muted" />}>
          <LocationMap value={value} onPick={onChange} />
        </Suspense>
      </div>
      <p aria-live="polite" className={`text-sm ${message ? 'text-destructive' : 'text-primary'}`}>
        {message ?? (value ? 'Location set.' : '')}
      </p>
    </fieldset>
  )
}
