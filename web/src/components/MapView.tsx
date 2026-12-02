import { useEffect, useMemo } from 'react'
import { MapContainer, Marker, TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import type { Listing } from '../types'

const BERLIN_CENTER: [number, number] = [52.527, 13.42]

const HEART = '<svg viewBox="0 0 24 24" width="14" height="14"><path d="M12 20.5s-7.5-4.6-9.3-9.4C1.5 7.9 3.6 4.5 7 4.5c2 0 3.6 1.1 5 2.9 1.4-1.8 3-2.9 5-2.9 3.4 0 5.5 3.4 4.3 6.6-1.8 4.8-9.3 9.4-9.3 9.4z" fill="currentColor"/></svg>'

function pinIcon(l: Listing, selected: boolean, isNew: boolean, favorite: boolean) {
  const cls = ['pin', favorite ? 'is-fav' : isNew ? 'is-new' : '', !l.active ? 'is-closed' : '', selected ? 'is-selected' : '']
    .filter(Boolean)
    .join(' ')
  return L.divIcon({
    className: 'pin-wrap',
    html: `<span class="${cls}">${favorite ? HEART : ''}</span>`,
    iconSize: [26, 26],
    iconAnchor: [13, 13],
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
  isNew: (l: Listing) => boolean
  isFavorite: (l: Listing) => boolean
}

export function MapView({ listings, selected, onSelect, visibleKey, isNew, isFavorite }: Props) {
  const placed = useMemo(() => listings.filter((l) => l.lat != null && l.lng != null), [listings])
  return (
    <MapContainer center={BERLIN_CENTER} zoom={13} className="map" zoomControl={false} attributionControl>
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        maxZoom={19}
      />
      {placed.map((l) => (
        <Marker
          key={l.id}
          position={[l.lat!, l.lng!]}
          icon={pinIcon(l, selected?.id === l.id, isNew(l), isFavorite(l))}
          zIndexOffset={selected?.id === l.id ? 1000 : isFavorite(l) ? 500 : isNew(l) ? 200 : 0}
          eventHandlers={{ click: () => onSelect(l.id) }}
          title={l.title}
        />
      ))}
      <FlyTo listing={selected} />
      <Resize watch={visibleKey} />
    </MapContainer>
  )
}
