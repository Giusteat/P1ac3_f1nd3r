import { useEffect, useMemo } from 'react'
import { MapContainer, Marker, TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import type { Listing } from '../types'

const BERLIN_CENTER: [number, number] = [52.527, 13.42]

function pinIcon(l: Listing, selected: boolean) {
  const cls = ['pin', `v-${l.verdict ?? 'no'}`, selected ? 'is-selected' : '', l.location_precise ? '' : 'is-approx']
    .filter(Boolean)
    .join(' ')
  return L.divIcon({
    className: 'pin-wrap',
    html: `<span class="${cls}">${l.score ?? '–'}</span>`,
    iconSize: [34, 34],
    iconAnchor: [17, 17],
  })
}

function FlyTo({ listing }: { listing: Listing | null }) {
  const map = useMap()
  useEffect(() => {
    if (!listing?.lat || !listing?.lng) return
    const target: [number, number] = [listing.lat, listing.lng]
    const zoom = Math.max(map.getZoom(), 15)
    // Con la mappa nascosta (telefono, vista lista) l'animazione non ha dimensioni: si sposta e basta
    const { x, y } = map.getSize()
    if (x === 0 || y === 0) {
      map.setView(target, zoom, { animate: false })
      return
    }
    // Su schermo largo il dettaglio copre la destra della mappa: centra il pin nella parte libera
    const shift = window.innerWidth > 820 ? Math.min(250, x / 4) : 0
    const center = map.unproject(map.project(target, zoom).add([shift, 0]), zoom)
    map.flyTo(center, zoom, { duration: 0.6 })
  }, [listing, map])
  return null
}

function Resize({ watch }: { watch: unknown }) {
  const map = useMap()
  useEffect(() => {
    const t = setTimeout(() => map.invalidateSize(), 80)
    return () => clearTimeout(t)
  }, [watch, map])
  return null
}

interface Props {
  listings: Listing[]
  selected: Listing | null
  onSelect: (id: string) => void
  visibleKey: unknown
}

export function MapView({ listings, selected, onSelect, visibleKey }: Props) {
  const placed = useMemo(() => listings.filter((l) => l.lat != null && l.lng != null), [listings])
  return (
    <MapContainer center={BERLIN_CENTER} zoom={13} className="map" zoomControl={false} attributionControl>
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>'
        url="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png"
        subdomains="abcd"
        maxZoom={19}
      />
      {placed.map((l) => (
        <Marker
          key={l.id}
          position={[l.lat!, l.lng!]}
          icon={pinIcon(l, selected?.id === l.id)}
          zIndexOffset={selected?.id === l.id ? 1000 : (l.score ?? 0)}
          eventHandlers={{ click: () => onSelect(l.id) }}
          title={l.title}
        />
      ))}
      <FlyTo listing={selected} />
      <Resize watch={visibleKey} />
    </MapContainer>
  )
}
