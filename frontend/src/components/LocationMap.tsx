import 'leaflet/dist/leaflet.css'
import { useEffect } from 'react'
import { CircleMarker, MapContainer, TileLayer, useMap, useMapEvents } from 'react-leaflet'

export interface Coordinates {
  latitude: number
  longitude: number
}

const INDIA: [number, number] = [22.5, 79]
// Further out, one tap could be kilometres off, so taps zoom in instead of placing the pin.
const PIN_ZOOM = 14

function ClickToPlace({ onPick }: { onPick: (value: Coordinates) => void }) {
  const map = useMapEvents({
    click: ({ latlng }) => {
      if (map.getZoom() < PIN_ZOOM) {
        map.setView(latlng, Math.min(map.getZoom() + 5, PIN_ZOOM))
        return
      }
      const { lat, lng } = latlng.wrap()
      onPick({ latitude: lat, longitude: lng })
    },
  })
  return null
}

function FollowPin({ latitude, longitude }: Coordinates) {
  const map = useMap()
  useEffect(() => {
    map.setView([latitude, longitude], Math.max(map.getZoom(), PIN_ZOOM))
  }, [map, latitude, longitude])
  return null
}

interface LocationMapProps {
  value: Coordinates | null
  /** Leave out to show a map that cannot be changed. */
  onPick?: (value: Coordinates) => void
}

export default function LocationMap({ value, onPick }: LocationMapProps) {
  return (
    <MapContainer
      center={value ? [value.latitude, value.longitude] : INDIA}
      zoom={value ? PIN_ZOOM : 4}
      className="isolate size-full"
    >
      <TileLayer
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
      />
      {onPick && <ClickToPlace onPick={onPick} />}
      {value && (
        <>
          <FollowPin {...value} />
          <CircleMarker
            center={[value.latitude, value.longitude]}
            radius={10}
            pathOptions={{ color: '#14532d', weight: 3, fillColor: '#f58a32', fillOpacity: 1 }}
          />
        </>
      )}
    </MapContainer>
  )
}
