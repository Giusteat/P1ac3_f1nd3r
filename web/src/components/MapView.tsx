import { useEffect, useMemo, useState } from 'react'
import { MapContainer, Marker, TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import type { Item } from '../types'

const BERLIN_CENTER: [number, number] = [52.527, 13.42]

const HEART = '<svg viewBox="0 0 24 24" width="14" height="14"><path d="M12 20.5s-7.5-4.6-9.3-9.4C1.5 7.9 3.6 4.5 7 4.5c2 0 3.6 1.1 5 2.9 1.4-1.8 3-2.9 5-2.9 3.4 0 5.5 3.4 4.3 6.6-1.8 4.8-9.3 9.4-9.3 9.4z" fill="currentColor"/></svg>'

function pinIcon(projects: string[], active: boolean, selected: boolean, isNew: boolean, favorite: boolean) {
  const both = projects.length > 1
  const cls = ['pin', both ? 'pin--both' : `pin--${projects[0] ?? 'pole'}`, isNew ? 'is-new' : 'is-seen', !active ? 'is-closed' : '', selected ? 'is-selected' : '']
    .filter(Boolean)
    .join(' ')
  const size = isNew || selected ? 26 : 20
  return L.divIcon({
    className: 'pin-wrap',
    html: `<span class="${cls}">${favorite ? `<span class="pin__fav">${HEART}</span>` : ''}</span>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  })
}

// Casa: Knaackstraße 7. La posizione esatta si chiede una volta a OpenStreetMap e si ricorda nel browser.
const HOME_ADDRESS = 'Knaackstraße 7, 10405 Berlin'
const HOME_FALLBACK: [number, number] = [52.5325, 13.4198]
const HOME_KEY = 'place-finder:home:v1'
const HOUSE = '<svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true"><path d="M12 3.2 2.8 11h2.7v9h5.2v-5.6h2.6V20h5.2v-9h2.7z" fill="currentColor"/></svg>'
const homeIcon = L.divIcon({ className: 'pin-wrap', html: `<span class="home-pin">${HOUSE}</span>`, iconSize: [28, 28], iconAnchor: [14, 14] })

function useHome(): [number, number] {
  const [pos, setPos] = useState<[number, number]>(() => {
    try {
      const raw = localStorage.getItem(HOME_KEY)
      return raw ? (JSON.parse(raw) as [number, number]) : HOME_FALLBACK
    } catch {
      return HOME_FALLBACK
    }
  })
  useEffect(() => {
    try {
      if (localStorage.getItem(HOME_KEY)) return
    } catch {
      return
    }
    fetch(`https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(HOME_ADDRESS)}`)
      .then((r) => (r.ok ? r.json() : []))
      .then((j: { lat: string; lon: string }[]) => {
        if (!j[0]) return
        const p: [number, number] = [Number(j[0].lat), Number(j[0].lon)]
        setPos(p)
        try {
          localStorage.setItem(HOME_KEY, JSON.stringify(p))
        } catch {
          /* niente */
        }
      })
      .catch(() => {})
  }, [])
  return pos
}

function FlyTo({ listing }: { listing: Item['l'] | null }) {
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
  items: Item[]
  project: string
  selected: Item | null
  onSelect: (id: string) => void
  visibleKey: unknown
  isNew: (i: Item) => boolean
  isFavorite: (i: Item) => boolean
}

export function MapView({ items, project, selected, onSelect, visibleKey, isNew, isFavorite }: Props) {
  const home = useHome()
  const placed = useMemo(() => items.filter((i) => i.l.lat != null && i.l.lng != null), [items])
  return (
    <MapContainer center={BERLIN_CENTER} zoom={13} className="map" zoomControl={false} attributionControl>
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        maxZoom={19}
      />
      {placed.map((i) => (
        <Marker
          key={i.id}
          position={[i.l.lat!, i.l.lng!]}
          icon={pinIcon(project === 'all' ? (i.excluded ? i.allProjects : i.projects) : [project], i.active, selected?.id === i.id, isNew(i), isFavorite(i))}
          zIndexOffset={selected?.id === i.id ? 1000 : isFavorite(i) ? 500 : isNew(i) ? 200 : 0}
          eventHandlers={{ click: () => onSelect(i.id) }}
          title={i.l.kind ?? i.l.title}
        />
      ))}
      <Marker position={home} icon={homeIcon} zIndexOffset={2000} title="Casa, Knaackstraße 7" keyboard={false} />
      <FlyTo listing={selected?.l ?? null} />
      <Resize watch={visibleKey} />
    </MapContainer>
  )
}
